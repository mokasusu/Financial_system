package com.financial.modules.financialstatement.service.impl;

import com.financial.common.config.OcrProperties;
import com.financial.common.exception.*;
import com.financial.common.response.PageResponse;
import com.financial.common.storage.SupabaseStorageService;
import com.financial.modules.aianalysis.entity.AIAnalysis;
import com.financial.modules.aianalysis.repository.AIAnalysisRepository;
import com.financial.modules.assessment.entity.Assessment;
import com.financial.modules.assessment.repository.AssessmentRepository;
import com.financial.modules.calculationengine.entity.FinancialCalculation;
import com.financial.modules.calculationengine.repository.FinancialCalculationRepository;
import com.financial.modules.company.entity.Company;
import com.financial.modules.company.repository.CompanyRepository;
import com.financial.modules.financialstatement.dto.*;
import com.financial.modules.financialstatement.entity.FinancialStatement;
import com.financial.modules.financialstatement.entity.FinancialStatementItem;
import com.financial.modules.financialstatement.entity.FinancialStatementItemDraft;
import com.financial.modules.financialstatement.enums.FinancialStatementStatus;
import com.financial.modules.financialstatement.mapper.FinancialStatementMapper;
import com.financial.modules.financialstatement.repository.FinancialStatementItemDraftRepository;
import com.financial.modules.financialstatement.repository.FinancialStatementItemRepository;
import com.financial.modules.financialstatement.repository.FinancialStatementRepository;
import com.financial.modules.billing.enums.UsageFeature;
import com.financial.modules.billing.service.EntitlementService;
import com.financial.modules.financialstatement.service.FinancialIndicatorMappingService;
import com.financial.modules.financialstatement.service.FinancialStatementService;
import com.financial.modules.financialstatement.service.OcrIntegrationService;
import com.financial.modules.loanapplication.entity.LoanApplication;
import com.financial.modules.loanapplication.enums.LoanWorkflowStatus;
import com.financial.modules.loanapplication.repository.LoanApplicationRepository;
import com.financial.modules.riskanalysis.entity.RiskAnalysis;
import com.financial.modules.riskanalysis.repository.RiskAnalysisRepository;
import com.financial.modules.user.entity.User;
import com.financial.modules.user.repository.UserRepository;
import com.financial.modules.validation.entity.ValidationExecution;
import com.financial.modules.validation.repository.ValidationExecutionRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.web.multipart.MultipartFile;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.LocalDateTime;
import java.util.*;

@Service
public class FinancialStatementServiceImpl implements FinancialStatementService {

    private static final Logger log = LoggerFactory.getLogger(FinancialStatementServiceImpl.class);

    private static final Set<String> ALLOWED_EXTENSIONS = Set.of(
            "pdf", "png", "jpg", "jpeg", "tiff", "tif", "bmp", "webp", "txt"
    );

    private final FinancialStatementRepository statementRepository;
    private final FinancialStatementItemRepository itemRepository;
    private final FinancialStatementItemDraftRepository draftRepository;
    private final CompanyRepository companyRepository;
    private final UserRepository userRepository;
    private final OcrIntegrationService ocrIntegrationService;
    private final FinancialStatementMapper statementMapper;
    private final OcrProperties ocrProperties;
    private final AIAnalysisRepository aiAnalysisRepository;
    private final AssessmentRepository assessmentRepository;
    private final RiskAnalysisRepository riskAnalysisRepository;
    private final FinancialCalculationRepository calculationRepository;
    private final ValidationExecutionRepository validationExecutionRepository;
    private final LoanApplicationRepository loanApplicationRepository;
    private final SupabaseStorageService supabaseStorageService;
    private final FinancialIndicatorMappingService manualTemplateService = new FinancialIndicatorMappingService();

    @Autowired(required = false)
    private EntitlementService entitlementService;

    public static final String MANUAL_ENTRY_CONTENT_TYPE = "application/x-manual-entry";

    public FinancialStatementServiceImpl(
            FinancialStatementRepository statementRepository,
            FinancialStatementItemRepository itemRepository,
            FinancialStatementItemDraftRepository draftRepository,
            CompanyRepository companyRepository,
            UserRepository userRepository,
            OcrIntegrationService ocrIntegrationService,
            FinancialStatementMapper statementMapper,
            OcrProperties ocrProperties,
            AIAnalysisRepository aiAnalysisRepository,
            AssessmentRepository assessmentRepository,
            RiskAnalysisRepository riskAnalysisRepository,
            FinancialCalculationRepository calculationRepository,
            ValidationExecutionRepository validationExecutionRepository) {
        this(
                statementRepository,
                itemRepository,
                draftRepository,
                companyRepository,
                userRepository,
                ocrIntegrationService,
                statementMapper,
                ocrProperties,
                aiAnalysisRepository,
                assessmentRepository,
                riskAnalysisRepository,
                calculationRepository,
                validationExecutionRepository,
                null,
                null
        );
    }

    @Autowired
    public FinancialStatementServiceImpl(
            FinancialStatementRepository statementRepository,
            FinancialStatementItemRepository itemRepository,
            FinancialStatementItemDraftRepository draftRepository,
            CompanyRepository companyRepository,
            UserRepository userRepository,
            OcrIntegrationService ocrIntegrationService,
            FinancialStatementMapper statementMapper,
            OcrProperties ocrProperties,
            AIAnalysisRepository aiAnalysisRepository,
            AssessmentRepository assessmentRepository,
            RiskAnalysisRepository riskAnalysisRepository,
            FinancialCalculationRepository calculationRepository,
            ValidationExecutionRepository validationExecutionRepository,
            LoanApplicationRepository loanApplicationRepository,
            SupabaseStorageService supabaseStorageService) {
        this.statementRepository = statementRepository;
        this.itemRepository = itemRepository;
        this.draftRepository = draftRepository;
        this.companyRepository = companyRepository;
        this.userRepository = userRepository;
        this.ocrIntegrationService = ocrIntegrationService;
        this.statementMapper = statementMapper;
        this.ocrProperties = ocrProperties;
        this.aiAnalysisRepository = aiAnalysisRepository;
        this.assessmentRepository = assessmentRepository;
        this.riskAnalysisRepository = riskAnalysisRepository;
        this.calculationRepository = calculationRepository;
        this.validationExecutionRepository = validationExecutionRepository;
        this.loanApplicationRepository = loanApplicationRepository;
        this.supabaseStorageService = supabaseStorageService;
    }

    @Override
    @Transactional
    public FinancialStatementUploadResponse uploadFinancialStatement(
            Long userId,
            MultipartFile file,
            String period,
            Boolean enableAi,
            Boolean storeImages) {
        return uploadFinancialStatement(userId, null, file, period, enableAi, storeImages);
    }

    @Override
    @Transactional
    public FinancialStatementUploadResponse uploadFinancialStatement(
            Long userId,
            Long loanApplicationId,
            MultipartFile file,
            String period,
            Boolean enableAi,
            Boolean storeImages) {

        User user = userRepository.findById(userId)
                .orElseThrow(() -> new UserNotFoundException("User not found with ID: " + userId));

        LoanApplication loanApplication = null;
        Company company = null;

        if (loanApplicationRepository != null) {
            if (loanApplicationId != null) {
                loanApplication = loanApplicationRepository.findByIdAndCreatedByIdAndDeletedFalse(loanApplicationId, userId)
                        .orElseThrow(() -> new LoanApplicationNotFoundException(loanApplicationId));
            } else {
                loanApplication = loanApplicationRepository.findTopByCreatedByIdAndDeletedFalseOrderByUpdatedAtDesc(userId)
                        .orElse(null);
            }
            company = companyRepository.findByUserIdAndDeletedFalse(userId).orElse(null);
            if (loanApplication == null && company == null) {
                throw new LoanApplicationNotFoundException("Chưa có hồ sơ yêu cầu vay vốn nào. Vui lòng khởi tạo hồ sơ vay trước khi tải BCTC.");
            }
        } else {
            company = companyRepository.findByUserIdAndDeletedFalse(userId)
                    .orElseThrow(() -> new CompanyNotFoundException("No active company found for user ID: " + userId + ". Please create a company profile first."));
        }

        if (entitlementService != null) {
            entitlementService.assertAvailable(userId, UsageFeature.OCR);
        }

        validateFile(file);
        String sanitizedFilename = sanitizeFilename(file.getOriginalFilename());

        byte[] fileBytes;
        try {
            fileBytes = file.getBytes();
        } catch (IOException e) {
            throw new InvalidFileException("Không thể đọc dữ liệu tệp tải lên: " + e.getMessage());
        }

        String localStoragePath = null;
        String supabaseStoragePath = null;
        String supabaseFileUrl = null;
        Long folderId = loanApplication != null ? loanApplication.getId() : (company != null ? company.getId() : userId);

        // Tạm thời comment phần lưu file BCTC lên Supabase Storage, chuyển sang lưu local trên ổ đĩa
        /*
        if (supabaseStorageService != null && supabaseStorageService.isEnabled()) {
            String objectKey = "loans/" + folderId + "/" + System.currentTimeMillis() + "_"
                    + UUID.randomUUID().toString().substring(0, 8) + "_" + sanitizedFilename;
            SupabaseStorageService.StoredObjectInfo stored = supabaseStorageService.uploadFile(
                    objectKey,
                    fileBytes,
                    file.getContentType()
            );
            supabaseStoragePath = stored.fullStoragePath();
            supabaseFileUrl = stored.publicUrl();
        } else {
            localStoragePath = storeFileLocally(folderId, fileBytes, sanitizedFilename);
        }
        */
        localStoragePath = storeFileLocally(folderId, fileBytes, sanitizedFilename);

        if (loanApplication != null && loanApplication.getWorkflowStatus() == LoanWorkflowStatus.DRAFT) {
            loanApplication.setWorkflowStatus(LoanWorkflowStatus.ANALYZING);
            loanApplicationRepository.save(loanApplication);
        }

        FinancialStatement statement = FinancialStatement.builder()
                .loanApplication(loanApplication)
                .company(company)
                .uploadedBy(user)
                .fileName(sanitizedFilename)
                .filePath(localStoragePath)
                .supabaseStoragePath(supabaseStoragePath)
                .supabaseFileUrl(supabaseFileUrl)
                .fileSize(file.getSize())
                .contentType(file.getContentType())
                .period(period != null && !period.isBlank() ? period : "current")
                .processingStatus(FinancialStatementStatus.QUEUED)
                .uploadedAt(LocalDateTime.now())
                .isDraft(true)
                .deleted(false)
                .build();

        FinancialStatement savedStatement = statementRepository.save(statement);
        if (entitlementService != null) {
            entitlementService.reserve(userId, UsageFeature.OCR, savedStatement.getId());
        }
        log.info("Financial statement record {} created in QUEUED status (loanApp={}, company={})",
                savedStatement.getId(),
                loanApplication != null ? loanApplication.getId() : null,
                company != null ? company.getId() : null);

        Long statementId = savedStatement.getId();
        boolean shouldStoreImages = Boolean.TRUE.equals(storeImages);
        runAfterCommit(() -> ocrIntegrationService.processFinancialStatementAsync(statementId, fileBytes, shouldStoreImages));

        return FinancialStatementUploadResponse.builder()
                .id(savedStatement.getId())
                .status(FinancialStatementStatus.QUEUED)
                .message("Financial statement has been received and queued for processing.")
                .build();
    }

    @Override
    @Transactional
    public FinancialStatementUploadResponse createManualStatement(
            Long userId, Long loanApplicationId, String period, String accountingStandard) {

        User user = userRepository.findById(userId)
                .orElseThrow(() -> new UserNotFoundException("User not found with ID: " + userId));

        LoanApplication loanApplication = null;
        Company company = companyRepository.findByUserIdAndDeletedFalse(userId).orElse(null);

        if (loanApplicationRepository != null) {
            if (loanApplicationId != null) {
                loanApplication = loanApplicationRepository.findByIdAndCreatedByIdAndDeletedFalse(loanApplicationId, userId)
                        .orElseThrow(() -> new LoanApplicationNotFoundException(loanApplicationId));
            } else {
                loanApplication = loanApplicationRepository.findTopByCreatedByIdAndDeletedFalseOrderByUpdatedAtDesc(userId)
                        .orElse(null);
            }
        }
        if (loanApplication == null && company == null) {
            throw new LoanApplicationNotFoundException("Chưa có hồ sơ yêu cầu vay vốn nào. Vui lòng khởi tạo hồ sơ vay trước khi nhập BCTC.");
        }

        if (loanApplication != null && loanApplication.getWorkflowStatus() == LoanWorkflowStatus.DRAFT) {
            loanApplication.setWorkflowStatus(LoanWorkflowStatus.ANALYZING);
            loanApplicationRepository.save(loanApplication);
        }

        FinancialStatement statement = FinancialStatement.builder()
                .loanApplication(loanApplication)
                .company(company)
                .uploadedBy(user)
                .fileName("Nhập thủ công")
                .fileSize(0L)
                .contentType(MANUAL_ENTRY_CONTENT_TYPE)
                .period(period != null && !period.isBlank() ? period : "current")
                .processingStatus(FinancialStatementStatus.REVIEWING_DATA)
                .uploadedAt(LocalDateTime.now())
                .processingCompletedAt(LocalDateTime.now())
                .isDraft(true)
                .deleted(false)
                .build();

        List<FinancialStatementItem> items = manualTemplateService.buildManualTemplateItems(statement, accountingStandard);
        FinancialStatement saved = statementRepository.save(statement);
        for (FinancialStatementItem item : items) {
            item.setFinancialStatement(saved);
        }
        itemRepository.saveAll(items);

        log.info("Manual financial statement {} created by user {} with {} template items", saved.getId(), userId, items.size());

        return FinancialStatementUploadResponse.builder()
                .id(saved.getId())
                .status(FinancialStatementStatus.REVIEWING_DATA)
                .message("Đã tạo báo cáo nhập thủ công. Vui lòng nhập các chỉ số tài chính.")
                .build();
    }

    @Override
    @Transactional
    public FinancialStatementStatusResponse triggerExtraction(Long userId, Long statementId) {
        FinancialStatement statement = getOwnedStatement(userId, statementId);

        if (MANUAL_ENTRY_CONTENT_TYPE.equals(statement.getContentType())) {
            throw new InvalidStatementStatusException("Manual-entry statements have no source file and cannot be processed by OCR.");
        }

        if (entitlementService != null) {
            entitlementService.reserve(userId, UsageFeature.OCR, statementId);
        }

        statement.setProcessingStatus(FinancialStatementStatus.QUEUED);
        statement.setErrorMessage(null);
        statement.setErrorCode(null);
        FinancialStatement saved = statementRepository.save(statement);

        log.info("Triggering OCR extraction for statement ID: {}", statementId);
        Long targetStatementId = saved.getId();
        runAfterCommit(() -> ocrIntegrationService.processFinancialStatementAsync(targetStatementId));

        return statementMapper.toStatusResponse(saved);
    }

    private void runAfterCommit(Runnable action) {
        if (TransactionSynchronizationManager.isSynchronizationActive()) {
            TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    action.run();
                }
            });
        } else {
            action.run();
        }
    }

    @Override
    @Transactional(readOnly = true)
    public FinancialStatementStatusResponse getFinancialStatementStatus(Long userId, Long statementId) {
        FinancialStatement statement = getOwnedStatement(userId, statementId);
        return statementMapper.toStatusResponse(statement);
    }

    @Override
    @Transactional(readOnly = true)
    public FinancialStatementResponse getFinancialStatement(Long userId, Long statementId) {
        FinancialStatement statement = getOwnedStatement(userId, statementId);
        return statementMapper.toResponse(statement);
    }

    @Override
    @Transactional(readOnly = true)
    public StatementFileDownload getStatementFile(Long userId, Long statementId) {
        FinancialStatement statement = getOwnedStatement(userId, statementId);
        String contentType = statement.getContentType() != null && !statement.getContentType().isBlank()
                ? statement.getContentType()
                : "application/pdf";

        /*
        if (supabaseStorageService != null && supabaseStorageService.isEnabled()
                && statement.getSupabaseStoragePath() != null && !statement.getSupabaseStoragePath().isBlank()) {
            byte[] fileBytes = supabaseStorageService.downloadFile(statement.getSupabaseStoragePath());
            return new StatementFileDownload(new ByteArrayResource(fileBytes), statement.getFileName(), contentType);
        }
        */

        if (statement.getFilePath() == null || statement.getFilePath().isBlank()) {
            throw new StatementNotFoundException("Document file path not recorded for statement ID: " + statementId);
        }

        File file = new File(statement.getFilePath());
        if (!file.exists()) {
            throw new StatementNotFoundException("Document file not found on disk at: " + statement.getFilePath());
        }

        Resource resource = new FileSystemResource(file);
        return new StatementFileDownload(resource, statement.getFileName(), contentType);
    }

    @Override
    @Transactional(readOnly = true)
    public List<FinancialStatementItemResponse> getFinancialStatementItems(Long userId, Long statementId) {
        FinancialStatement statement = getOwnedStatement(userId, statementId);
        List<FinancialStatementItem> items = itemRepository.findByFinancialStatementId(statement.getId());
        return items.stream()
                .sorted(FinancialStatementMapper.ITEM_DISPLAY_COMPARATOR)
                .map(statementMapper::toItemResponse)
                .toList();
    }

    @Override
    @Transactional
    public List<FinancialStatementItemResponse> updateFinancialStatementItems(
            Long userId,
            Long statementId,
            FinancialStatementItemUpdateRequest request) {

        FinancialStatement statement = getOwnedStatement(userId, statementId);

        if (statement.getProcessingStatus() == FinancialStatementStatus.DATA_CONFIRMED) {
            throw new InvalidStatementStatusException("Financial data has already been confirmed and cannot be edited.");
        }

        List<FinancialStatementItem> statementItems = itemRepository.findByFinancialStatementId(statement.getId());
        Map<Long, FinancialStatementItem> itemMap = new HashMap<>();
        for (FinancialStatementItem item : statementItems) {
            itemMap.put(item.getId(), item);
        }

        List<FinancialStatementItemDraft> draftsToSave = new ArrayList<>();

        for (FinancialStatementItemUpdateRequest.ItemUpdate update : request.getItems()) {
            FinancialStatementItem item = itemMap.get(update.getId());
            if (item == null) {
                throw new StatementNotFoundException("Indicator item ID " + update.getId() + " does not belong to financial statement ID: " + statementId);
            }

            FinancialStatementItemDraft draft = item.getDraft();
            if (draft == null) {
                draft = FinancialStatementItemDraft.builder()
                        .financialStatementItem(item)
                        .currentValue(update.getCurrentValue())
                        .previousValue(update.getPreviousValue())
                        .edited(true)
                        .editedAt(LocalDateTime.now())
                        .build();
                item.setDraft(draft);
            } else {
                draft.setCurrentValue(update.getCurrentValue());
                draft.setPreviousValue(update.getPreviousValue());
                draft.setEdited(true);
                draft.setEditedAt(LocalDateTime.now());
            }

            draftsToSave.add(draft);
        }

        draftRepository.saveAll(draftsToSave);
        log.info("Updated {} indicator drafts for statement ID {}", draftsToSave.size(), statementId);

        return itemRepository.findByFinancialStatementId(statementId).stream()
                .sorted(FinancialStatementMapper.ITEM_DISPLAY_COMPARATOR)
                .map(statementMapper::toItemResponse)
                .toList();
    }

    @Override
    @Transactional
    public List<FinancialStatementItemResponse> resetFinancialStatementItems(Long userId, Long statementId) {
        FinancialStatement statement = getOwnedStatement(userId, statementId);

        if (statement.getProcessingStatus() == FinancialStatementStatus.DATA_CONFIRMED) {
            throw new InvalidStatementStatusException("Financial data has already been confirmed and cannot be reset.");
        }

        List<FinancialStatementItem> items = itemRepository.findByFinancialStatementId(statement.getId());
        List<FinancialStatementItemDraft> draftsToSave = new ArrayList<>();

        for (FinancialStatementItem item : items) {
            FinancialStatementItemDraft draft = item.getDraft();
            if (draft != null) {
                draft.setCurrentValue(item.getCurrentValue());
                draft.setPreviousValue(item.getPreviousValue());
                draft.setEdited(false);
                draft.setEditedAt(null);
                draftsToSave.add(draft);
            }
        }

        draftRepository.saveAll(draftsToSave);
        log.info("Reset {} indicator drafts back to original OCR values for statement ID {}", draftsToSave.size(), statementId);

        return itemRepository.findByFinancialStatementId(statementId).stream()
                .sorted(FinancialStatementMapper.ITEM_DISPLAY_COMPARATOR)
                .map(statementMapper::toItemResponse)
                .toList();
    }

    @Override
    @Transactional
    public FinancialStatementResponse confirmFinancialData(
            Long userId,
            Long statementId,
            FinancialStatementConfirmRequest request) {
        FinancialStatement statement = getOwnedStatement(userId, statementId);

        if (statement.getProcessingStatus() != FinancialStatementStatus.COMPLETED &&
            statement.getProcessingStatus() != FinancialStatementStatus.REVIEWING_DATA) {
            throw new InvalidStatementStatusException("Cannot confirm statement with status: " + statement.getProcessingStatus()
                    + ". Only COMPLETED or REVIEWING_DATA statements can be confirmed.");
        }

        if (request != null) {
            if (request.getFiscalYear() != null) {
                statement.setFiscalYear(request.getFiscalYear());
            }
            if (request.getPeriod() != null && !request.getPeriod().isBlank()) {
                statement.setPeriod(request.getPeriod().trim());
            }
            if (request.getAsOfDate() != null) {
                statement.setAsOfDate(request.getAsOfDate());
            }
            if (request.getCurrentPeriodLabel() != null && !request.getCurrentPeriodLabel().isBlank()) {
                statement.setCurrentPeriodLabel(request.getCurrentPeriodLabel().trim());
            }
            if (request.getPreviousPeriodLabel() != null && !request.getPreviousPeriodLabel().isBlank()) {
                statement.setPreviousPeriodLabel(request.getPreviousPeriodLabel().trim());
            }
        }

        statement.setProcessingStatus(FinancialStatementStatus.DATA_CONFIRMED);
        FinancialStatement saved = statementRepository.save(statement);

        if (saved.getLoanApplication() != null && loanApplicationRepository != null) {
            LoanApplication loanApp = saved.getLoanApplication();
            loanApp.setWorkflowStatus(LoanWorkflowStatus.READY_FOR_PROPOSAL);
            loanApplicationRepository.save(loanApp);
        }

        log.info("Financial statement ID {} confirmed successfully by user {}", statementId, userId);
        return statementMapper.toResponse(saved);
    }

    @Override
    @Transactional
    public FinancialStatementStatusResponse cancelProcessing(Long userId, Long statementId) {
        FinancialStatement statement = getOwnedStatement(userId, statementId);

        FinancialStatementStatus currentStatus = statement.getProcessingStatus();

        if (currentStatus == FinancialStatementStatus.QUEUED) {
            statement.setProcessingStatus(FinancialStatementStatus.CANCELLED);
            statement.setErrorMessage("Statement processing was cancelled by user.");
            FinancialStatement saved = statementRepository.save(statement);
            if (entitlementService != null) {
                entitlementService.refundQuietly(UsageFeature.OCR, statementId);
            }
            return statementMapper.toStatusResponse(saved);
        } else if (currentStatus == FinancialStatementStatus.PROCESSING) {
            statement.setProcessingStatus(FinancialStatementStatus.CANCEL_REQUESTED);
            statement.setErrorMessage("Cancellation requested. Background OCR job will not persist results.");
            FinancialStatement saved = statementRepository.save(statement);
            if (entitlementService != null) {
                entitlementService.refundQuietly(UsageFeature.OCR, statementId);
            }
            return statementMapper.toStatusResponse(saved);
        } else {
            throw new InvalidStatementStatusException("Cannot cancel statement in status: " + currentStatus
                    + ". Only QUEUED or PROCESSING requests can be cancelled.");
        }
    }

    @Override
    @Transactional(readOnly = true)
    public PageResponse<FinancialStatementResponse> getFinancialStatements(
            Long userId,
            Integer fiscalYear,
            String period,
            FinancialStatementStatus status,
            Pageable pageable) {
        return getFinancialStatements(userId, null, false, fiscalYear, period, status, pageable);
    }

    @Override
    @Transactional(readOnly = true)
    public PageResponse<FinancialStatementResponse> getFinancialStatements(
            Long userId,
            Long loanApplicationId,
            Boolean includeDrafts,
            Integer fiscalYear,
            String period,
            FinancialStatementStatus status,
            Pageable pageable) {

        Page<FinancialStatement> page;
        boolean withDrafts = Boolean.TRUE.equals(includeDrafts);

        if (loanApplicationRepository != null) {
            LoanApplication resolvedLoan = null;
            if (loanApplicationId != null) {
                resolvedLoan = loanApplicationRepository.findByIdAndCreatedByIdAndDeletedFalse(loanApplicationId, userId)
                        .orElseThrow(() -> new LoanApplicationNotFoundException(loanApplicationId));
            } else {
                resolvedLoan = loanApplicationRepository.findTopByCreatedByIdAndDeletedFalseOrderByUpdatedAtDesc(userId)
                        .orElse(null);
            }

            if (resolvedLoan != null) {
                page = statementRepository.findByLoanApplicationIdWithFilters(
                        resolvedLoan.getId(), withDrafts, fiscalYear, period, status, pageable
                );
                return toPageResponse(page);
            }

            Optional<Company> companyOpt = companyRepository.findByUserIdAndDeletedFalse(userId);
            if (companyOpt.isPresent()) {
                page = statementRepository.findByCompanyIdWithFilters(
                        companyOpt.get().getId(), fiscalYear, period, status, pageable
                );
                return toPageResponse(page);
            }

            return PageResponse.<FinancialStatementResponse>builder()
                    .items(Collections.emptyList())
                    .pageNumber(pageable.getPageNumber())
                    .pageSize(pageable.getPageSize())
                    .totalElements(0L)
                    .totalPages(0)
                    .isFirst(true)
                    .isLast(true)
                    .build();
        }

        Company company = companyRepository.findByUserIdAndDeletedFalse(userId)
                .orElseThrow(() -> new CompanyNotFoundException("No active company found for user ID: " + userId));

        page = statementRepository.findByCompanyIdWithFilters(
                company.getId(), fiscalYear, period, status, pageable
        );
        return toPageResponse(page);
    }

    private PageResponse<FinancialStatementResponse> toPageResponse(Page<FinancialStatement> page) {
        List<FinancialStatementResponse> responses = page.getContent().stream()
                .map(statementMapper::toResponse)
                .toList();

        return PageResponse.<FinancialStatementResponse>builder()
                .items(responses)
                .pageNumber(page.getNumber())
                .pageSize(page.getSize())
                .totalElements(page.getTotalElements())
                .totalPages(page.getTotalPages())
                .isFirst(page.isFirst())
                .isLast(page.isLast())
                .build();
    }

    private FinancialStatement getOwnedStatement(Long userId, Long statementId) {
        if (loanApplicationRepository != null) {
            Optional<FinancialStatement> foundOpt = statementRepository.findByIdAndDeletedFalse(statementId);
            if (foundOpt.isPresent()) {
                FinancialStatement st = foundOpt.get();
                if (st.getLoanApplication() != null && st.getLoanApplication().getCreatedBy() != null
                        && st.getLoanApplication().getCreatedBy().getId().equals(userId)) {
                    return st;
                }
                if (st.getUploadedBy() != null && st.getUploadedBy().getId().equals(userId)) {
                    return st;
                }
                Optional<Company> companyOpt = companyRepository.findByUserIdAndDeletedFalse(userId);
                if (companyOpt.isPresent() && st.getCompany() != null
                        && st.getCompany().getId().equals(companyOpt.get().getId())) {
                    return st;
                }
            }
            throw new StatementNotFoundException("Financial statement not found with ID: " + statementId);
        }

        Company company = companyRepository.findByUserIdAndDeletedFalse(userId)
                .orElseThrow(() -> new CompanyNotFoundException("No active company found for user ID: " + userId));

        return statementRepository.findByIdAndCompanyId(statementId, company.getId())
                .orElseThrow(() -> new StatementNotFoundException("Financial statement not found with ID: " + statementId + " for your company."));
    }

    private void validateFile(MultipartFile file) {
        if (file == null || file.isEmpty()) {
            throw new InvalidFileException("Uploaded file cannot be null or empty");
        }

        long maxBytes = (long) ocrProperties.getMaxUploadMb() * 1024 * 1024;
        if (file.getSize() > maxBytes) {
            throw new FileTooLargeException(ocrProperties.getMaxUploadMb());
        }

        String originalFilename = file.getOriginalFilename();
        if (originalFilename == null || originalFilename.isBlank()) {
            throw new InvalidFileException("Filename is missing");
        }

        String extension = getFileExtension(originalFilename).toLowerCase();
        if (!ALLOWED_EXTENSIONS.contains(extension)) {
            throw new UnsupportedFileTypeException("Unsupported file type: ." + extension + ". Supported types are: " + String.join(", ", ALLOWED_EXTENSIONS));
        }
    }

    private String getFileExtension(String filename) {
        int lastDot = filename.lastIndexOf('.');
        if (lastDot == -1 || lastDot == filename.length() - 1) {
            return "";
        }
        return filename.substring(lastDot + 1);
    }

    private String sanitizeFilename(String filename) {
        if (filename == null) return "statement.pdf";
        String clean = Paths.get(filename).getFileName().toString();
        clean = clean.replaceAll("[^a-zA-Z0-9._-]", "_");
        return clean.isEmpty() ? "statement.pdf" : clean;
    }

    private String storeFileLocally(Long folderId, byte[] fileBytes, String sanitizedFilename) {
        String uploadDir = "uploads" + File.separator + "statements" + File.separator + folderId;
        File dir = new File(uploadDir);
        if (!dir.exists()) {
            dir.mkdirs();
        }

        String uniqueFileName = System.currentTimeMillis() + "_" + UUID.randomUUID().toString().substring(0, 8) + "_" + sanitizedFilename;
        Path targetPath = Paths.get(uploadDir, uniqueFileName);

        try {
            Files.write(targetPath, fileBytes);
            return targetPath.toAbsolutePath().toString();
        } catch (IOException e) {
            throw new RuntimeException("Failed to store uploaded financial statement file locally: " + e.getMessage(), e);
        }
    }

    @Override
    @Transactional
    public void deleteFinancialStatement(Long userId, Long statementId) {
        FinancialStatement statement = getOwnedStatement(userId, statementId);

        if (Boolean.FALSE.equals(statement.getIsDraft())) {
            log.info("Soft-deleting official financial statement ID {} for user ID {}", statementId, userId);
            statement.setDeleted(true);
            statement.setDeletedAt(LocalDateTime.now());
            statementRepository.save(statement);
            /*
            if (supabaseStorageService != null && statement.getSupabaseStoragePath() != null) {
                supabaseStorageService.deleteFileQuietly(statement.getSupabaseStoragePath());
            }
            */
        } else {
            log.info("Hard-deleting draft financial statement session ID {} for user ID {}", statementId, userId);
            executeHardDelete(statement);
        }
    }

    @Override
    @Transactional
    public FinancialStatementResponse finalizeStatement(Long userId, Long statementId) {
        FinancialStatement statement = getOwnedStatement(userId, statementId);

        if (statement.getProcessingStatus() != FinancialStatementStatus.DATA_CONFIRMED) {
            throw new UnconfirmedStatementException("Báo cáo tài chính chưa được xác nhận số liệu kế toán trước khi lưu.");
        }

        statement.setIsDraft(false);
        FinancialStatement saved = statementRepository.save(statement);

        if (saved.getLoanApplication() != null && loanApplicationRepository != null) {
            LoanApplication loanApp = saved.getLoanApplication();
            loanApp.setWorkflowStatus(LoanWorkflowStatus.READY_FOR_PROPOSAL);
            loanApplicationRepository.save(loanApp);
        }

        return statementMapper.toResponse(saved);
    }

    @Override
    @Transactional
    public void hardDeleteDraft(Long statementId) {
        statementRepository.findById(statementId).ifPresent(statement -> {
            if (Boolean.TRUE.equals(statement.getIsDraft())) {
                log.info("Executing scheduled hard delete of abandoned draft statement ID {}", statementId);
                executeHardDelete(statement);
            }
        });
    }

    private void executeHardDelete(FinancialStatement statement) {
        Long statementId = statement.getId();

        List<AIAnalysis> aiAnalyses = aiAnalysisRepository.findByFinancialStatementId(statementId);
        if (!aiAnalyses.isEmpty()) {
            aiAnalysisRepository.deleteAll(aiAnalyses);
        }

        List<Assessment> assessments = assessmentRepository.findByFinancialStatementIdOrderByAssessmentVersionDesc(statementId);
        if (!assessments.isEmpty()) {
            assessmentRepository.deleteAll(assessments);
        }

        List<RiskAnalysis> riskAnalyses = riskAnalysisRepository.findByFinancialStatementIdOrderByAnalysisVersionDesc(statementId);
        if (!riskAnalyses.isEmpty()) {
            riskAnalysisRepository.deleteAll(riskAnalyses);
        }

        List<FinancialCalculation> calculations = calculationRepository.findByFinancialStatementIdOrderByCalculationVersionDesc(statementId);
        if (!calculations.isEmpty()) {
            calculationRepository.deleteAll(calculations);
        }

        List<ValidationExecution> validations = validationExecutionRepository.findByFinancialStatementIdOrderByExecutedAtDesc(statementId);
        if (!validations.isEmpty()) {
            validationExecutionRepository.deleteAll(validations);
        }

        /*
        if (supabaseStorageService != null && statement.getSupabaseStoragePath() != null) {
            supabaseStorageService.deleteFileQuietly(statement.getSupabaseStoragePath());
        }
        */

        if (statement.getFilePath() != null && !statement.getFilePath().isBlank()) {
            try {
                File file = new File(statement.getFilePath());
                if (file.exists() && file.isFile()) {
                    file.delete();
                }
            } catch (Exception e) {
                log.warn("Failed to delete physical file on disk for statement ID {}: {}", statementId, e.getMessage());
            }
        }

        statementRepository.delete(statement);
    }
}
