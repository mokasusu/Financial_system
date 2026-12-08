package com.financial.modules.aianalysis.service.impl;

import com.financial.modules.billing.enums.UsageFeature;
import com.financial.modules.billing.service.EntitlementService;
import com.financial.common.exception.*;
import com.financial.modules.aianalysis.config.OpenRouterProperties;
import com.financial.modules.aianalysis.dto.*;
import com.financial.modules.aianalysis.dto.internal.AIAnalysisInputPayload;
import com.financial.modules.aianalysis.entity.AIAnalysis;
import com.financial.modules.aianalysis.enums.AIAnalysisStatus;
import com.financial.modules.aianalysis.enums.AIReviewStatus;
import com.financial.modules.aianalysis.mapper.AIAnalysisMapper;
import com.financial.modules.aianalysis.repository.AIAnalysisRepository;
import com.financial.modules.aianalysis.service.AIAnalysisAsyncProcessor;
import com.financial.modules.aianalysis.service.AIAnalysisPayloadBuilder;
import com.financial.modules.aianalysis.service.AIAnalysisService;
import com.financial.modules.assessment.entity.Assessment;
import com.financial.modules.assessment.repository.AssessmentRepository;
import com.financial.modules.calculationengine.entity.FinancialCalculation;
import com.financial.modules.calculationengine.repository.FinancialCalculationRepository;
import com.financial.modules.company.entity.Company;
import com.financial.modules.company.repository.CompanyRepository;
import com.financial.modules.financialstatement.entity.FinancialStatement;
import com.financial.modules.financialstatement.enums.FinancialStatementStatus;
import com.financial.modules.riskanalysis.entity.RiskAnalysis;
import com.financial.modules.riskanalysis.repository.RiskAnalysisRepository;
import com.financial.modules.validation.entity.ValidationExecution;
import com.financial.modules.validation.repository.ValidationExecutionRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import java.util.List;
import java.util.Optional;

@Slf4j
@Service
@RequiredArgsConstructor
public class AIAnalysisServiceImpl implements AIAnalysisService {

    private final AIAnalysisRepository aiAnalysisRepository;
    private final AssessmentRepository assessmentRepository;
    private final CompanyRepository companyRepository;
    private final FinancialCalculationRepository calculationRepository;
    private final ValidationExecutionRepository validationRepository;
    private final RiskAnalysisRepository riskAnalysisRepository;
    private final AIAnalysisPayloadBuilder payloadBuilder;
    private final AIAnalysisAsyncProcessor asyncProcessor;
    private final AIAnalysisMapper mapper;
    private final OpenRouterProperties openRouterProperties;
    private final EntitlementService entitlementService;

    @Override
    @Transactional
    public AIAnalysisResponse generateAIAnalysis(Long userId, Long assessmentId, AIAnalysisGenerateRequest request) {
        log.info("Requesting AI financial analysis for assessment ID {} by user ID {}", assessmentId, userId);

        ResolvedAssessmentContext ctx = resolveOwnedAssessment(userId, assessmentId);
        Assessment assessment = ctx.assessment();
        Company company = ctx.company();

        FinancialStatement statement = assessment.getFinancialStatement();
        if (statement == null) {
            throw new UpstreamDataUnavailableException("FINANCIAL_STATEMENT", "Financial statement associated with assessment is missing.");
        }
        if (statement.getProcessingStatus() != FinancialStatementStatus.DATA_CONFIRMED) {
            throw new UnconfirmedStatementException(statement.getId(),
                    statement.getProcessingStatus() != null ? statement.getProcessingStatus().name() : "NULL");
        }

        FinancialCalculation calculation = assessment.getFinancialCalculation();
        if (calculation == null) {
            calculation = calculationRepository.findTopByFinancialStatementIdOrderByCalculationVersionDesc(statement.getId())
                    .orElse(null);
        }
        if (calculation == null || calculation.getResults() == null || calculation.getResults().isEmpty()) {
            throw new UpstreamDataUnavailableException("CALCULATION", "Financial calculation results are missing or incomplete for assessment ID: " + assessmentId);
        }

        ValidationExecution validation = assessment.getValidationExecution();
        if (validation == null) {
            validation = validationRepository.findTopByFinancialStatementIdOrderByExecutedAtDesc(statement.getId())
                    .orElse(null);
        }

        RiskAnalysis riskAnalysis = riskAnalysisRepository.findTopByFinancialStatementIdOrderByAnalysisVersionDesc(statement.getId())
                .orElseThrow(() -> new UpstreamDataUnavailableException("RISK_ANALYSIS", "Risk analysis results are missing for financial statement ID: " + statement.getId() + ". Please execute risk analysis prior to AI analysis."));

        Optional<AIAnalysis> runningAnalysis = aiAnalysisRepository.findFirstByAssessmentIdAndStatusIn(
                assessmentId,
                List.of(AIAnalysisStatus.PENDING, AIAnalysisStatus.PROCESSING)
        );
        if (runningAnalysis.isPresent()) {
            AIAnalysis running = runningAnalysis.get();
            java.time.LocalDateTime createdAt = running.getCreatedAt();
            boolean isStale = createdAt != null && createdAt.isBefore(java.time.LocalDateTime.now().minusMinutes(3));

            if (isStale) {
                log.warn("Detected stale AIAnalysis ID {} for assessment ID {} in status {} created at {}. Marking as FAILED and allowing retry.",
                        running.getId(), assessmentId, running.getStatus(), createdAt);
                running.setStatus(AIAnalysisStatus.FAILED);
                running.setErrorCode("ANALYSIS_TIMED_OUT");
                running.setErrorMessage("AI analysis process timed out or was interrupted. Automatically cancelled to allow retry.");
                running.setCompletedAt(java.time.LocalDateTime.now());
                aiAnalysisRepository.save(running);
                entitlementService.refundQuietly(UsageFeature.AI, running.getId());
            } else {
                throw new ConcurrentAIAnalysisException(assessmentId,
                        "Hệ thống đang tiến hành phân tích AI cho hồ sơ đánh giá #" + assessmentId + " (Trạng thái: " + running.getStatus() + "). Vui lòng đợi trong giây lát.");
            }
        }

        AIAnalysisInputPayload payload = payloadBuilder.buildPayload(
                assessment, statement, company, calculation, validation, riskAnalysis
        );

        int nextVersion = aiAnalysisRepository.countByAssessmentId(assessmentId) + 1;
        String modelToUse = (request != null && request.getModelOverride() != null && !request.getModelOverride().isBlank())
                ? request.getModelOverride().trim()
                : openRouterProperties.getModel();

        AIAnalysis analysis = AIAnalysis.builder()
                .assessment(assessment)
                .financialStatement(statement)
                .company(company)
                .financialCalculation(calculation)
                .validationExecution(validation)
                .riskAnalysis(riskAnalysis)
                .analysisVersion(nextVersion)
                .confirmedDataVersion(assessment.getConfirmedDataVersion())
                .provider("OPENROUTER")
                .model(modelToUse)
                .status(AIAnalysisStatus.PENDING)
                .reviewStatus(AIReviewStatus.PENDING)
                .build();

        AIAnalysis saved = aiAnalysisRepository.save(analysis);
        entitlementService.reserve(userId, UsageFeature.AI, saved.getId());
        log.info("Registered new AIAnalysis ID {} (version {}) in PENDING status. Triggering async task.", saved.getId(), saved.getAnalysisVersion());

        Long savedAnalysisId = saved.getId();
        if (TransactionSynchronizationManager.isSynchronizationActive()) {
            TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    asyncProcessor.processAIAnalysisAsync(savedAnalysisId, payload, modelToUse);
                }
            });
        } else {
            asyncProcessor.processAIAnalysisAsync(savedAnalysisId, payload, modelToUse);
        }

        return mapper.toAnalysisResponse(saved);
    }

    @Override
    @Transactional(readOnly = true)
    public AIAnalysisResponse getLatestAIAnalysis(Long userId, Long assessmentId) {
        resolveOwnedAssessment(userId, assessmentId);

        AIAnalysis analysis = aiAnalysisRepository.findTopByAssessmentIdOrderByAnalysisVersionDesc(assessmentId)
                .orElseThrow(() -> new AIAnalysisNotFoundException("No AI analysis found for assessment ID: " + assessmentId));

        return mapper.toAnalysisResponse(analysis);
    }

    @Override
    @Transactional(readOnly = true)
    public AIAnalysisResponse getAIAnalysisById(Long userId, Long analysisId) {
        AIAnalysis analysis = getOwnedAnalysis(userId, analysisId);
        return mapper.toAnalysisResponse(analysis);
    }

    @Override
    @Transactional(readOnly = true)
    public Page<AIAnalysisHistoryResponse> getAIAnalysisHistory(Long userId, Long assessmentId, Pageable pageable) {
        resolveOwnedAssessment(userId, assessmentId);

        Page<AIAnalysis> page = aiAnalysisRepository.findByAssessmentIdOrderByAnalysisVersionDesc(assessmentId, pageable);
        return page.map(mapper::toHistoryResponse);
    }

    @Override
    @Transactional
    public AIAnalysisResponse updateFinalComment(Long userId, Long analysisId, AIAnalysisFinalCommentRequest request) {
        AIAnalysis analysis = getOwnedAnalysis(userId, analysisId);

        if (analysis.getStatus() != AIAnalysisStatus.COMPLETED) {
            throw new InvalidAIAnalysisStateException("Cannot update final comment for AI analysis in status: " + analysis.getStatus());
        }

        analysis.setFinalComment(request.getFinalComment());
        analysis.setReviewStatus(AIReviewStatus.EDITED);

        AIAnalysis saved = aiAnalysisRepository.save(analysis);
        return mapper.toAnalysisResponse(saved);
    }

    @Override
    @Transactional
    public AIAnalysisResponse approveAIAnalysis(Long userId, Long analysisId) {
        AIAnalysis analysis = getOwnedAnalysis(userId, analysisId);

        if (analysis.getStatus() != AIAnalysisStatus.COMPLETED) {
            throw new InvalidAIAnalysisStateException("Cannot approve AI analysis in status: " + analysis.getStatus());
        }

        analysis.setReviewStatus(AIReviewStatus.APPROVED);
        AIAnalysis saved = aiAnalysisRepository.save(analysis);
        return mapper.toAnalysisResponse(saved);
    }

    @Override
    @Transactional
    public AIAnalysisResponse rejectAIAnalysis(Long userId, Long analysisId) {
        AIAnalysis analysis = getOwnedAnalysis(userId, analysisId);

        if (analysis.getStatus() != AIAnalysisStatus.COMPLETED) {
            throw new InvalidAIAnalysisStateException("Cannot reject AI analysis in status: " + analysis.getStatus());
        }

        analysis.setReviewStatus(AIReviewStatus.REJECTED);
        AIAnalysis saved = aiAnalysisRepository.save(analysis);
        return mapper.toAnalysisResponse(saved);
    }

    @Override
    @Transactional
    public AIAnalysisResponse generateAIAnalysisForStatement(Long userId, Long statementId, AIAnalysisGenerateRequest request) {
        Assessment assessment = assessmentRepository.findTopByFinancialStatementIdOrderByAssessmentVersionDesc(statementId)
                .orElseThrow(() -> new UpstreamDataUnavailableException("ASSESSMENT",
                        "Chưa có hồ sơ đánh giá sức khỏe cho báo cáo ID: " + statementId + ". Vui lòng chạy tính toán thẩm định trước."));

        return generateAIAnalysis(userId, assessment.getId(), request);
    }

    @Override
    @Transactional
    public AIAnalysisResponse updateFinalCommentForStatement(Long userId, Long statementId, AIAnalysisFinalCommentRequest request) {
        List<AIAnalysis> list = aiAnalysisRepository.findByFinancialStatementId(statementId);
        if (list.isEmpty()) {
            return createManualAnalysisWithComment(userId, statementId, request);
        }        AIAnalysis latest = list.get(list.size() - 1);
        return updateFinalComment(userId, latest.getId(), request);
    }

    /**
     * Manual-comment path (no AI used): persists the user's own commentary as a COMPLETED/EDITED analysis row
     * so dashboards and credit proposal reports read it exactly like an AI-authored comment.
     */
    private AIAnalysisResponse createManualAnalysisWithComment(
            Long userId, Long statementId, AIAnalysisFinalCommentRequest request) {
        Assessment assessment = assessmentRepository.findTopByFinancialStatementIdOrderByAssessmentVersionDesc(statementId)
                .orElseThrow(() -> new AIAnalysisNotFoundException(
                        "Chưa có kết quả đánh giá cho báo cáo ID: " + statementId + ". Vui lòng chạy tính toán thẩm định trước khi nhập nhận xét."));

        ResolvedAssessmentContext context = resolveOwnedAssessment(userId, assessment.getId());

        AIAnalysis manual = AIAnalysis.builder()
                .assessment(assessment)
                .financialStatement(assessment.getFinancialStatement())
                .company(context.company())
                .analysisVersion(aiAnalysisRepository.countByAssessmentId(assessment.getId()) + 1)
                .provider("MANUAL")
                .model("MANUAL")
                .status(AIAnalysisStatus.COMPLETED)
                .reviewStatus(AIReviewStatus.EDITED)
                .finalComment(request.getFinalComment())
                .completedAt(java.time.LocalDateTime.now())
                .build();

        return mapper.toAnalysisResponse(aiAnalysisRepository.save(manual));
    }

    private record ResolvedAssessmentContext(Assessment assessment, Company company) {}

    private ResolvedAssessmentContext resolveOwnedAssessment(Long userId, Long assessmentId) {
        Optional<Assessment> assessmentOpt = assessmentRepository.findById(assessmentId);
        if (assessmentOpt.isPresent()) {
            Assessment assessment = assessmentOpt.get();
            FinancialStatement st = assessment.getFinancialStatement();
            if (st != null && st.getLoanApplication() != null && st.getLoanApplication().getCreatedBy() != null) {
                if (!st.getLoanApplication().getCreatedBy().getId().equals(userId)) {
                    throw new AssessmentNotFoundException("Assessment not found with ID: " + assessmentId);
                }
                return new ResolvedAssessmentContext(assessment, assessment.getCompany());
            }
            if (st != null && st.getUploadedBy() != null && st.getUploadedBy().getId().equals(userId)) {
                return new ResolvedAssessmentContext(assessment, assessment.getCompany());
            }
        }

        Company company = getOwnedCompany(userId);
        Assessment assessment = assessmentOpt
                .orElseThrow(() -> new AssessmentNotFoundException("Assessment not found with ID: " + assessmentId));
        if (assessment.getCompany() == null || !assessment.getCompany().getId().equals(company.getId())) {
            throw new AssessmentNotFoundException("Assessment not found with ID: " + assessmentId);
        }
        return new ResolvedAssessmentContext(assessment, company);
    }

    private AIAnalysis getOwnedAnalysis(Long userId, Long analysisId) {
        Optional<AIAnalysis> directOpt = aiAnalysisRepository.findById(analysisId);
        if (directOpt.isPresent()) {
            AIAnalysis a = directOpt.get();
            FinancialStatement st = a.getFinancialStatement();
            if (st != null && st.getLoanApplication() != null && st.getLoanApplication().getCreatedBy() != null) {
                if (!st.getLoanApplication().getCreatedBy().getId().equals(userId)) {
                    throw new AIAnalysisNotFoundException(analysisId);
                }
                return a;
            }
            if (st != null && st.getUploadedBy() != null && st.getUploadedBy().getId().equals(userId)) {
                return a;
            }
        }

        Company company = getOwnedCompany(userId);
        return aiAnalysisRepository.findByIdAndCompanyId(analysisId, company.getId())
                .orElseThrow(() -> new AIAnalysisNotFoundException(analysisId));
    }

    private Company getOwnedCompany(Long userId) {
        return companyRepository.findByUserIdAndDeletedFalse(userId)
                .orElseThrow(() -> new StatementNotFoundException("User does not have an associated active company"));
    }
}
