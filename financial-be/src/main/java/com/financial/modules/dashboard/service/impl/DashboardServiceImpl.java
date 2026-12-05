package com.financial.modules.dashboard.service.impl;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.financial.common.exception.LoanApplicationNotFoundException;
import com.financial.common.exception.StatementNotFoundException;
import com.financial.modules.aianalysis.entity.*;
import com.financial.modules.aianalysis.repository.AIAnalysisRepository;
import com.financial.modules.assessment.entity.Assessment;
import com.financial.modules.assessment.entity.AssessmentDetail;
import com.financial.modules.assessment.enums.HealthClassification;
import com.financial.modules.assessment.repository.AssessmentRepository;
import com.financial.modules.calculationengine.entity.FinancialCalculation;
import com.financial.modules.calculationengine.entity.FinancialCalculationResult;
import com.financial.modules.calculationengine.enums.CalculationStatus;
import com.financial.modules.calculationengine.repository.FinancialCalculationRepository;
import com.financial.modules.company.entity.Company;
import com.financial.modules.company.repository.CompanyRepository;
import com.financial.modules.dashboard.dto.*;
import com.financial.modules.dashboard.service.DashboardService;
import com.financial.modules.evaluationcriteria.entity.EvaluationCriteria;
import com.financial.modules.evaluationcriteria.enums.ComparisonOperator;
import com.financial.modules.evaluationcriteria.repository.EvaluationCriteriaRepository;
import com.financial.modules.financialindicator.enums.EvaluationDirection;
import com.financial.modules.financialstatement.entity.FinancialStatement;
import com.financial.modules.financialstatement.entity.FinancialStatementItem;
import com.financial.modules.financialstatement.entity.FinancialStatementItemDraft;
import com.financial.modules.financialstatement.enums.FinancialStatementType;
import com.financial.modules.financialstatement.enums.FinancialStatementStatus;
import com.financial.modules.financialstatement.repository.FinancialStatementRepository;
import com.financial.modules.industry.entity.IndustryGroup;
import com.financial.modules.industry.entity.IndustryThreshold;
import com.financial.modules.industry.service.IndustryService;
import com.financial.modules.loanapplication.entity.LoanApplication;
import com.financial.modules.loanapplication.repository.LoanApplicationRepository;
import com.financial.modules.riskanalysis.entity.IdentifiedRisk;
import com.financial.modules.riskanalysis.entity.RiskAnalysis;
import com.financial.modules.riskanalysis.enums.RiskCategory;
import com.financial.modules.riskanalysis.enums.RiskSeverity;
import com.financial.modules.riskanalysis.enums.RiskStatus;
import com.financial.modules.riskanalysis.repository.RiskAnalysisRepository;
import com.financial.modules.validation.entity.ValidationExecution;
import com.financial.modules.validation.entity.ValidationResult;
import com.financial.modules.validation.repository.ValidationExecutionRepository;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

@Slf4j
@Service
public class DashboardServiceImpl implements DashboardService {

    private final CompanyRepository companyRepository;
    private final FinancialStatementRepository statementRepository;
    private final FinancialCalculationRepository calculationRepository;
    private final AssessmentRepository assessmentRepository;
    private final ValidationExecutionRepository validationExecutionRepository;
    private final RiskAnalysisRepository riskAnalysisRepository;
    private final AIAnalysisRepository aiAnalysisRepository;
    private final EvaluationCriteriaRepository evaluationCriteriaRepository;
    private final ObjectMapper objectMapper;
    private final LoanApplicationRepository loanApplicationRepository;
    private final IndustryService industryService;

    public DashboardServiceImpl(
            CompanyRepository companyRepository,
            FinancialStatementRepository statementRepository,
            FinancialCalculationRepository calculationRepository,
            AssessmentRepository assessmentRepository,
            ValidationExecutionRepository validationExecutionRepository,
            RiskAnalysisRepository riskAnalysisRepository,
            AIAnalysisRepository aiAnalysisRepository,
            EvaluationCriteriaRepository evaluationCriteriaRepository,
            ObjectMapper objectMapper) {
        this(
                companyRepository,
                statementRepository,
                calculationRepository,
                assessmentRepository,
                validationExecutionRepository,
                riskAnalysisRepository,
                aiAnalysisRepository,
                evaluationCriteriaRepository,
                objectMapper,
                null,
                null
        );
    }

    @Autowired
    public DashboardServiceImpl(
            CompanyRepository companyRepository,
            FinancialStatementRepository statementRepository,
            FinancialCalculationRepository calculationRepository,
            AssessmentRepository assessmentRepository,
            ValidationExecutionRepository validationExecutionRepository,
            RiskAnalysisRepository riskAnalysisRepository,
            AIAnalysisRepository aiAnalysisRepository,
            EvaluationCriteriaRepository evaluationCriteriaRepository,
            ObjectMapper objectMapper,
            LoanApplicationRepository loanApplicationRepository,
            IndustryService industryService) {
        this.companyRepository = companyRepository;
        this.statementRepository = statementRepository;
        this.calculationRepository = calculationRepository;
        this.assessmentRepository = assessmentRepository;
        this.validationExecutionRepository = validationExecutionRepository;
        this.riskAnalysisRepository = riskAnalysisRepository;
        this.aiAnalysisRepository = aiAnalysisRepository;
        this.evaluationCriteriaRepository = evaluationCriteriaRepository;
        this.objectMapper = objectMapper;
        this.loanApplicationRepository = loanApplicationRepository;
        this.industryService = industryService;
    }

    private static final List<String> CORE_KPIS = List.of(
            "CURRENT_RATIO",
            "DEBT_TO_EQUITY",
            "ROA",
            "ROE"
    );

    private static final Pattern QUARTER_PERIOD_PATTERN = Pattern.compile(
            "(?:Q|QUÝ)\\s*(IV|III|II|I|[1-4])\\s*[/-]?\\s*(20\\d{2})" +
                    "|(20\\d{2})\\s*[/-]?\\s*(?:Q|QUÝ)\\s*(IV|III|II|I|[1-4])",
            Pattern.CASE_INSENSITIVE
    );
    private static final Pattern QUARTER_ONLY_PATTERN = Pattern.compile(
            "(?:Q|QUÝ)\\s*(IV|III|II|I|[1-4])",
            Pattern.CASE_INSENSITIVE
    );
    private static final Pattern REPORT_DATE_PATTERN = Pattern.compile(
            "\\b(\\d{1,2})[/-](\\d{1,2})[/-](20\\d{2})\\b|\\b(20\\d{2})-(\\d{2})-(\\d{2})\\b"
    );
    private static final Pattern YEAR_PATTERN = Pattern.compile("20\\d{2}");

    private static final Map<String, String> KPI_NAMES = Map.of(
            "CURRENT_RATIO", "Khả năng thanh toán hiện hành",
            "DEBT_TO_EQUITY", "Hệ số nợ trên vốn chủ sở hữu",
            "ROA", "Tỷ suất sinh lời trên tổng tài sản",
            "ROE", "Tỷ suất sinh lời trên vốn chủ sở hữu"
    );

    private static final Map<String, List<String>> CATEGORY_RATIOS = new LinkedHashMap<>();

    static {
        CATEGORY_RATIOS.put("LIQUIDITY", List.of("CURRENT_RATIO", "QUICK_RATIO", "CASH_RATIO"));
        CATEGORY_RATIOS.put("SOLVENCY", List.of("DEBT_TO_EQUITY", "DEBT_RATIO", "EQUITY_RATIO"));
        CATEGORY_RATIOS.put("PROFITABILITY", List.of("ROA", "ROE", "NET_PROFIT_MARGIN", "GROSS_PROFIT_MARGIN"));
        CATEGORY_RATIOS.put("EFFICIENCY", List.of("ASSET_TURNOVER", "INVENTORY_TURNOVER", "RECEIVABLES_TURNOVER", "PAYABLES_TURNOVER"));
    }

    private static final Map<String, String> CATEGORY_NAMES = Map.of(
            "LIQUIDITY", "Thanh khoản",
            "SOLVENCY", "Đòn bẩy & Khả năng trả nợ",
            "PROFITABILITY", "Hiệu suất sinh lời",
            "EFFICIENCY", "Hiệu quả hoạt động"
    );

    private static final Map<String, String> ALL_RATIO_NAMES = new HashMap<>();

    static {
        ALL_RATIO_NAMES.put("CURRENT_RATIO", "Khả năng thanh toán hiện hành");
        ALL_RATIO_NAMES.put("QUICK_RATIO", "Khả năng thanh toán nhanh");
        ALL_RATIO_NAMES.put("CASH_RATIO", "Khả năng thanh toán tức thời");
        ALL_RATIO_NAMES.put("DEBT_TO_EQUITY", "Hệ số nợ trên vốn chủ sở hữu");
        ALL_RATIO_NAMES.put("DEBT_RATIO", "Hệ số nợ");
        ALL_RATIO_NAMES.put("EQUITY_RATIO", "Hệ số vốn chủ sở hữu");
        ALL_RATIO_NAMES.put("ROA", "Tỷ suất sinh lời trên tổng tài sản");
        ALL_RATIO_NAMES.put("ROE", "Tỷ suất sinh lời trên vốn chủ sở hữu");
        ALL_RATIO_NAMES.put("NET_PROFIT_MARGIN", "Biên lợi nhuận ròng");
        ALL_RATIO_NAMES.put("GROSS_PROFIT_MARGIN", "Biên lợi nhuận gộp");
        ALL_RATIO_NAMES.put("ASSET_TURNOVER", "Vòng quay tổng tài sản");
        ALL_RATIO_NAMES.put("INVENTORY_TURNOVER", "Vòng quay hàng tồn kho");
        ALL_RATIO_NAMES.put("RECEIVABLES_TURNOVER", "Vòng quay khoản phải thu");
        ALL_RATIO_NAMES.put("PAYABLES_TURNOVER", "Vòng quay khoản phải trả");
    }

    @Override
    @Transactional(readOnly = true)
    public List<DashboardFinancialGrowthPointDTO> getFinancialGrowth(Long userId, Long loanApplicationId) {
        if (loanApplicationRepository == null) {
            throw new IllegalStateException("Loan application repository is required for financial growth data.");
        }

        loanApplicationRepository.findByIdAndCreatedByIdAndDeletedFalse(loanApplicationId, userId)
                .orElseThrow(() -> new LoanApplicationNotFoundException(loanApplicationId));

        Map<String, FinancialStatement> latestStatementByPeriod = new HashMap<>();
        statementRepository.findConfirmedByLoanApplicationIdAndProcessingStatus(
                        loanApplicationId, FinancialStatementStatus.DATA_CONFIRMED)
                .stream()
                .filter(statement -> statement.getProcessingStatus() == FinancialStatementStatus.DATA_CONFIRMED)
                .filter(statement -> !Boolean.TRUE.equals(statement.getIsDraft()))
                .filter(statement -> !Boolean.TRUE.equals(statement.getDeleted()))
                .forEach(statement -> {
                    GrowthPeriod period = resolveGrowthPeriod(statement);
                    if (period == null) {
                        return;
                    }
                    FinancialStatement current = latestStatementByPeriod.get(period.key());
                    if (current == null || isMoreRecentlyUpdated(statement, current)) {
                        latestStatementByPeriod.put(period.key(), statement);
                    }
                });

        return latestStatementByPeriod.values().stream()
                .map(statement -> {
                    GrowthPeriod period = resolveGrowthPeriod(statement);
                    return DashboardFinancialGrowthPointDTO.builder()
                            .periodKey(period.key())
                            .periodLabel(period.label())
                            .periodKind(period.kind())
                            .netRevenue(findGrowthValue(statement.getItems(), "NET_REVENUE", Set.of("10"),
                                    FinancialStatementType.INCOME_STATEMENT))
                            .netProfit(findGrowthValue(statement.getItems(), "NET_PROFIT", Set.of("60"),
                                    FinancialStatementType.INCOME_STATEMENT))
                            .totalAssets(findGrowthValue(statement.getItems(), "TOTAL_ASSETS", Set.of("270", "280"),
                                    FinancialStatementType.BALANCE_SHEET))
                            .totalLiabilities(findGrowthValue(statement.getItems(), "TOTAL_LIABILITIES", Set.of("300"),
                                    FinancialStatementType.BALANCE_SHEET))
                            .build();
                })
                .sorted(Comparator.comparingInt(point -> growthPeriodOrder(point.getPeriodKey())))
                .toList();
    }

    private BigDecimal findGrowthValue(
            List<FinancialStatementItem> items,
            String indicatorKey,
            Set<String> codes,
            FinancialStatementType statementType
    ) {
        if (items == null) {
            return null;
        }

        for (FinancialStatementItem item : items) {
            if (item.getKey() != null && indicatorKey.equalsIgnoreCase(item.getKey().trim())) {
                return activeCurrentValue(item);
            }
        }

        for (FinancialStatementItem item : items) {
            if (codes.contains(item.getCode())
                    && item.getStatementType() == statementType) {
                return activeCurrentValue(item);
            }
        }
        return null;
    }

    private BigDecimal activeCurrentValue(FinancialStatementItem item) {
        FinancialStatementItemDraft draft = item.getDraft();
        return draft != null && draft.getCurrentValue() != null
                ? draft.getCurrentValue()
                : item.getCurrentValue();
    }

    private GrowthPeriod resolveGrowthPeriod(FinancialStatement statement) {
        String currentPeriodLabel = statement.getCurrentPeriodLabel();
        String period = statement.getPeriod();
        Integer fiscalYear = statement.getFiscalYear();

        GrowthPeriod quarter = resolveExplicitQuarter(currentPeriodLabel, fiscalYear);
        if (quarter == null) {
            quarter = resolveExplicitQuarter(period, fiscalYear);
        }
        if (quarter != null) {
            return quarter;
        }

        ReportDate reportDate = resolveReportDate(currentPeriodLabel);
        if (reportDate == null) {
            reportDate = resolveReportDate(period);
        }
        if (reportDate == null && statement.getAsOfDate() != null) {
            reportDate = new ReportDate(statement.getAsOfDate().getYear(), statement.getAsOfDate().getMonthValue());
        }
        if (reportDate != null && reportDate.month() < 12) {
            int quarterNumber = (reportDate.month() - 1) / 3 + 1;
            return quarterPeriod(Integer.toString(reportDate.year()), Integer.toString(quarterNumber));
        }

        String year = fiscalYear != null
                ? fiscalYear.toString()
                : findYear(currentPeriodLabel);
        if (year == null) {
            year = findYear(period);
        }
        if (year == null && reportDate != null) {
            year = Integer.toString(reportDate.year());
        }
        if (year == null) {
            return null;
        }
        return new GrowthPeriod("FY" + year, "FY" + year, "annual");
    }

    private GrowthPeriod resolveExplicitQuarter(String periodText, Integer fiscalYear) {
        if (periodText == null || periodText.isBlank()) {
            return null;
        }

        Matcher quarterMatcher = QUARTER_PERIOD_PATTERN.matcher(periodText);
        if (quarterMatcher.find()) {
            String year = quarterMatcher.group(2) != null ? quarterMatcher.group(2) : quarterMatcher.group(3);
            String quarterToken = quarterMatcher.group(1) != null ? quarterMatcher.group(1) : quarterMatcher.group(4);
            return quarterPeriod(year, quarterToken);
        }

        Matcher quarterOnlyMatcher = QUARTER_ONLY_PATTERN.matcher(periodText);
        String year = fiscalYear != null ? fiscalYear.toString() : findYear(periodText);
        if (quarterOnlyMatcher.find() && year != null) {
            return quarterPeriod(year, quarterOnlyMatcher.group(1));
        }
        return null;
    }

    private GrowthPeriod quarterPeriod(String year, String quarterToken) {
        String quarter = switch (quarterToken.toUpperCase(Locale.ROOT)) {
            case "I" -> "1";
            case "II" -> "2";
            case "III" -> "3";
            case "IV" -> "4";
            default -> quarterToken;
        };
        return new GrowthPeriod(year + "-Q" + quarter, "Q" + quarter + "/" + year, "quarter");
    }

    private ReportDate resolveReportDate(String periodText) {
        if (periodText == null || periodText.isBlank()) {
            return null;
        }
        Matcher dateMatcher = REPORT_DATE_PATTERN.matcher(periodText);
        ReportDate lastDate = null;
        while (dateMatcher.find()) {
            int year = Integer.parseInt(dateMatcher.group(3) != null
                    ? dateMatcher.group(3)
                    : dateMatcher.group(4));
            int month = Integer.parseInt(dateMatcher.group(2) != null
                    ? dateMatcher.group(2)
                    : dateMatcher.group(5));
            if (month >= 1 && month <= 12) {
                lastDate = new ReportDate(year, month);
            }
        }
        return lastDate;
    }

    private String findYear(String periodText) {
        if (periodText == null || periodText.isBlank()) {
            return null;
        }
        Matcher yearMatcher = YEAR_PATTERN.matcher(periodText);
        return yearMatcher.find() ? yearMatcher.group() : null;
    }

    private boolean isMoreRecentlyUpdated(FinancialStatement candidate, FinancialStatement current) {
        LocalDateTime candidateUpdatedAt = candidate.getUpdatedAt() != null
                ? candidate.getUpdatedAt()
                : candidate.getCreatedAt();
        LocalDateTime currentUpdatedAt = current.getUpdatedAt() != null
                ? current.getUpdatedAt()
                : current.getCreatedAt();
        if (candidateUpdatedAt == null) {
            return false;
        }
        if (currentUpdatedAt == null || candidateUpdatedAt.isAfter(currentUpdatedAt)) {
            return true;
        }
        return candidateUpdatedAt.equals(currentUpdatedAt)
                && candidate.getId() != null
                && (current.getId() == null || candidate.getId() > current.getId());
    }

    private int growthPeriodOrder(String periodKey) {
        if (periodKey.startsWith("FY")) {
            return Integer.parseInt(periodKey.substring(2)) * 10;
        }
        int separator = periodKey.indexOf("-Q");
        return Integer.parseInt(periodKey.substring(0, separator)) * 10
                + Integer.parseInt(periodKey.substring(separator + 2));
    }

    private record GrowthPeriod(String key, String label, String kind) {
    }

    private record ReportDate(int year, int month) {
    }

    @Override
    @Transactional(readOnly = true)
    public DashboardOverviewResponse getDashboardOverview(Long userId, String period, Long financialStatementId) {
        return getDashboardOverview(userId, null, period, financialStatementId);
    }

    @Override
    @Transactional(readOnly = true)
    public DashboardOverviewResponse getDashboardOverview(
            Long userId,
            Long loanApplicationId,
            String period,
            Long financialStatementId
    ) {
        log.info("Aggregating complete dashboard overview for user ID {}, loanAppId: {}, period: {}, statementId: {}",
                userId, loanApplicationId, period, financialStatementId);

        LoanApplication loanApplication = resolveActiveLoanApplication(userId, loanApplicationId, financialStatementId);
        if (loanApplication != null) {
            return buildLoanApplicationDashboard(loanApplication, period, financialStatementId);
        }

        Optional<Company> companyOpt = companyRepository.findByUserIdAndDeletedFalse(userId);
        if (companyOpt.isEmpty()) {
            return buildEmptyCompanyDashboard();
        }

        Company company = companyOpt.get();
        FinancialStatement statement = resolveStatement(company, period, financialStatementId);
        if (statement == null) {
            return buildEmptyStatementDashboard(company);
        }

        return assembleOverview(buildContext(company, statement), statement, null);
    }

    private LoanApplication resolveActiveLoanApplication(Long userId, Long loanApplicationId, Long financialStatementId) {
        if (loanApplicationRepository == null) {
            return null;
        }
        if (loanApplicationId != null) {
            return loanApplicationRepository.findByIdAndCreatedByIdAndDeletedFalse(loanApplicationId, userId)
                    .orElse(null);
        }
        if (financialStatementId != null) {
            Optional<FinancialStatement> stOpt = statementRepository.findByIdAndDeletedFalse(financialStatementId);
            if (stOpt.isPresent()) {
                FinancialStatement st = stOpt.get();
                if (st.getLoanApplication() != null && st.getLoanApplication().getCreatedBy() != null
                        && st.getLoanApplication().getCreatedBy().getId().equals(userId)) {
                    return st.getLoanApplication();
                }
            }
        }
        return loanApplicationRepository.findTopByCreatedByIdAndDeletedFalseOrderByUpdatedAtDesc(userId)
                .orElse(null);
    }

    private DashboardOverviewResponse buildLoanApplicationDashboard(
            LoanApplication loanApp,
            String period,
            Long statementId
    ) {
        FinancialStatement statement = resolveLoanStatement(loanApp, period, statementId);
        IndustryGroup ig = loanApp.getIndustryGroup();

        if (statement == null) {
            DashboardContextResponse context = DashboardContextResponse.builder()
                    .loanApplicationId(loanApp.getId())
                    .loanApplicationCode(loanApp.getApplicationCode())
                    .industryGroupId(ig != null ? ig.getId() : null)
                    .industryGroupCode(ig != null ? ig.getGroupCode() : null)
                    .industryGroupName(ig != null ? ig.getGroupName() : null)
                    .companyName(loanApp.getCompanyName())
                    .taxCode(loanApp.getTaxCode())
                    .businessSector(loanApp.getBusinessDetail() != null ? loanApp.getBusinessDetail() : (ig != null ? ig.getGroupName() : null))
                    .hasCompany(true)
                    .hasFinancialStatement(false)
                    .dataStatus("NO_FINANCIAL_STATEMENT")
                    .build();

            DashboardDataStatusDTO statuses = DashboardDataStatusDTO.builder()
                    .companyStatus("READY")
                    .statementStatus("NO_FINANCIAL_STATEMENT")
                    .calculationStatus("NO_FINANCIAL_STATEMENT")
                    .validationStatus("NO_FINANCIAL_STATEMENT")
                    .assessmentStatus("NO_FINANCIAL_STATEMENT")
                    .riskStatus("NO_FINANCIAL_STATEMENT")
                    .aiStatus("NO_FINANCIAL_STATEMENT")
                    .build();

            return DashboardOverviewResponse.builder()
                    .context(context)
                    .dataStatuses(statuses)
                    .coreKpis(Collections.emptyList())
                    .financialRatios(Collections.emptyList())
                    .visualAnalytics(DashboardVisualAnalyticsResponse.builder()
                            .ratioComparisons(Collections.emptyList())
                            .capitalStructure(null)
                            .categoryOverview(Collections.emptyList())
                            .build())
                    .validation(buildEmptyValidationResponse("NO_FINANCIAL_STATEMENT"))
                    .riskOverview(buildEmptyRiskResponse("NO_FINANCIAL_STATEMENT"))
                    .aiCommentary(buildEmptyAICommentaryResponse("NO_FINANCIAL_STATEMENT"))
                    .build();
        }

        DashboardContextResponse context = DashboardContextResponse.builder()
                .loanApplicationId(loanApp.getId())
                .loanApplicationCode(loanApp.getApplicationCode())
                .industryGroupId(ig != null ? ig.getId() : null)
                .industryGroupCode(ig != null ? ig.getGroupCode() : null)
                .industryGroupName(ig != null ? ig.getGroupName() : null)
                .companyName(loanApp.getCompanyName())
                .taxCode(loanApp.getTaxCode())
                .businessSector(loanApp.getBusinessDetail() != null ? loanApp.getBusinessDetail() : (ig != null ? ig.getGroupName() : null))
                .accountingStandard(statement.getAccountingStandard())
                .selectedPeriod(statement.getPeriod() != null ? statement.getPeriod() : (statement.getFiscalYear() != null ? String.valueOf(statement.getFiscalYear()) : null))
                .currencyUnit(statement.getUnit() != null ? statement.getUnit() : "VND")
                .financialStatementId(statement.getId())
                .fileName(statement.getFileName())
                .financialStatementProcessingStatus(statement.getProcessingStatus().name())
                .hasCompany(true)
                .hasFinancialStatement(true)
                .dataStatus(statement.getProcessingStatus() == FinancialStatementStatus.DATA_CONFIRMED ? "READY" : statement.getProcessingStatus().name())
                .build();

        return assembleOverview(context, statement, ig != null ? ig.getId() : null);
    }

    private FinancialStatement resolveLoanStatement(LoanApplication loanApp, String period, Long statementId) {
        if (statementId != null) {
            FinancialStatement st = statementRepository.findByIdAndDeletedFalse(statementId)
                    .orElseThrow(() -> new StatementNotFoundException("Không tìm thấy báo cáo tài chính ID: " + statementId));
            if (st.getLoanApplication() == null || !st.getLoanApplication().getId().equals(loanApp.getId())) {
                throw new StatementNotFoundException("Báo cáo tài chính không thuộc hồ sơ vay vốn đang chọn.");
            }
            return st;
        }

        List<FinancialStatement> all = statementRepository
                .findByLoanApplicationIdAndDeletedFalseOrderByFiscalYearDescCreatedAtDesc(loanApp.getId());
        if (all.isEmpty()) {
            return null;
        }
        if (period != null && !period.isBlank()) {
            for (FinancialStatement s : all) {
                if (period.trim().equalsIgnoreCase(s.getPeriod())
                        || (s.getFiscalYear() != null && period.trim().equals(String.valueOf(s.getFiscalYear())))) {
                    return s;
                }
            }
        }
        for (FinancialStatement s : all) {
            if (s.getProcessingStatus() == FinancialStatementStatus.DATA_CONFIRMED) {
                return s;
            }
        }
        return all.get(0);
    }

    private DashboardOverviewResponse assembleOverview(
            DashboardContextResponse context,
            FinancialStatement statement,
            Long industryGroupId
    ) {
        boolean isConfirmed = statement.getProcessingStatus() == FinancialStatementStatus.DATA_CONFIRMED;

        ValidationExecution validationExecution = validationExecutionRepository
                .findTopByFinancialStatementIdOrderByExecutedAtDesc(statement.getId()).orElse(null);
        DashboardValidationResponse validationResponse = buildValidationResponse(validationExecution, statement);

        if (!isConfirmed) {
            DashboardDataStatusDTO dataStatuses = DashboardDataStatusDTO.builder()
                    .companyStatus("READY")
                    .statementStatus(statement.getProcessingStatus().name())
                    .calculationStatus("STATEMENT_NOT_CONFIRMED")
                    .validationStatus(validationExecution != null ? "READY" : "VALIDATION_NOT_AVAILABLE")
                    .assessmentStatus("STATEMENT_NOT_CONFIRMED")
                    .riskStatus("STATEMENT_NOT_CONFIRMED")
                    .aiStatus("STATEMENT_NOT_CONFIRMED")
                    .build();

            return DashboardOverviewResponse.builder()
                    .context(context)
                    .dataStatuses(dataStatuses)
                    .coreKpis(Collections.emptyList())
                    .financialRatios(Collections.emptyList())
                    .visualAnalytics(DashboardVisualAnalyticsResponse.builder()
                            .ratioComparisons(Collections.emptyList())
                            .capitalStructure(extractCapitalStructure(statement, Collections.emptyMap()))
                            .categoryOverview(Collections.emptyList())
                            .build())
                    .validation(validationResponse)
                    .riskOverview(buildEmptyRiskResponse("STATEMENT_NOT_CONFIRMED"))
                    .aiCommentary(buildEmptyAICommentaryResponse("STATEMENT_NOT_CONFIRMED"))
                    .build();
        }

        FinancialCalculation calculation = calculationRepository
                .findTopByFinancialStatementIdOrderByCalculationVersionDesc(statement.getId()).orElse(null);
        Assessment assessment = assessmentRepository
                .findTopByFinancialStatementIdOrderByAssessmentVersionDesc(statement.getId()).orElse(null);
        RiskAnalysis riskAnalysis = riskAnalysisRepository
                .findTopByFinancialStatementIdOrderByAnalysisVersionDesc(statement.getId()).orElse(null);
        AIAnalysis aiAnalysis = null;
        if (assessment != null) {
            aiAnalysis = aiAnalysisRepository
                    .findTopByAssessmentIdOrderByAnalysisVersionDesc(assessment.getId()).orElse(null);
        }

        Map<String, FinancialCalculationResult> calcMap = extractCalcMap(calculation);
        Map<String, AssessmentDetail> detailMap = extractDetailMap(assessment);
        Map<String, IndustryThreshold> thresholdMap = industryService != null
                ? industryService.getEffectiveThresholdMap(industryGroupId)
                : Collections.emptyMap();

        List<DashboardKPIResponse> coreKpis = buildCoreKpis(calcMap, detailMap, thresholdMap);
        List<DashboardCategoryResponse> categories = buildCategoryResponses(calcMap, detailMap, thresholdMap);
        DashboardVisualAnalyticsResponse visualAnalytics = buildVisualAnalytics(calcMap, detailMap, statement, categories);
        DashboardRiskResponse riskResponse = buildRiskResponse(riskAnalysis, null, null, null);
        DashboardAICommentaryResponse aiCommentary = buildAICommentaryResponse(aiAnalysis);

        DashboardDataStatusDTO dataStatuses = DashboardDataStatusDTO.builder()
                .companyStatus("READY")
                .statementStatus("READY")
                .calculationStatus(calculation != null ? "READY" : "CALCULATION_NOT_AVAILABLE")
                .validationStatus(validationExecution != null ? "READY" : "VALIDATION_NOT_AVAILABLE")
                .assessmentStatus(assessment != null ? "READY" : "ASSESSMENT_NOT_AVAILABLE")
                .riskStatus(riskAnalysis != null ? "READY" : "RISK_ANALYSIS_NOT_AVAILABLE")
                .aiStatus(aiAnalysis != null ? "READY" : "AI_ANALYSIS_NOT_AVAILABLE")
                .build();

        BigDecimal overallScore = assessment != null ? assessment.getOverallScore() : null;
        HealthClassification healthClassification = assessment != null ? assessment.getHealthClassification() : null;
        String healthClassificationDisplayName = healthClassification != null ? healthClassification.getDisplayName() : null;

        return DashboardOverviewResponse.builder()
                .context(context)
                .overallScore(overallScore)
                .healthClassification(healthClassification)
                .healthClassificationDisplayName(healthClassificationDisplayName)
                .dataStatuses(dataStatuses)
                .coreKpis(coreKpis)
                .financialRatios(categories)
                .visualAnalytics(visualAnalytics)
                .validation(validationResponse)
                .riskOverview(riskResponse)
                .aiCommentary(aiCommentary)
                .build();
    }

    @Override
    @Transactional(readOnly = true)
    public List<DashboardKPIResponse> getCoreKpis(Long userId, String period, Long financialStatementId) {
        log.info("Retrieving core KPIs for user ID {}", userId);
        Optional<Company> companyOpt = companyRepository.findByUserIdAndDeletedFalse(userId);
        if (companyOpt.isEmpty()) {
            return Collections.emptyList();
        }

        Company company = companyOpt.get();
        FinancialStatement statement = resolveStatement(company, period, financialStatementId);
        if (statement == null || statement.getProcessingStatus() != FinancialStatementStatus.DATA_CONFIRMED) {
            return Collections.emptyList();
        }

        FinancialCalculation calculation = calculationRepository
                .findTopByFinancialStatementIdOrderByCalculationVersionDesc(statement.getId()).orElse(null);
        Assessment assessment = assessmentRepository
                .findTopByFinancialStatementIdOrderByAssessmentVersionDesc(statement.getId()).orElse(null);

        Map<String, FinancialCalculationResult> calcMap = extractCalcMap(calculation);
        Map<String, AssessmentDetail> detailMap = extractDetailMap(assessment);

        return buildCoreKpis(calcMap, detailMap);
    }

    @Override
    @Transactional(readOnly = true)
    public List<DashboardCategoryResponse> getFinancialRatios(Long userId, String period, Long financialStatementId) {
        log.info("Retrieving all 14 financial ratios for user ID {}", userId);
        Optional<Company> companyOpt = companyRepository.findByUserIdAndDeletedFalse(userId);
        if (companyOpt.isEmpty()) {
            return Collections.emptyList();
        }

        Company company = companyOpt.get();
        FinancialStatement statement = resolveStatement(company, period, financialStatementId);
        if (statement == null || statement.getProcessingStatus() != FinancialStatementStatus.DATA_CONFIRMED) {
            return Collections.emptyList();
        }

        FinancialCalculation calculation = calculationRepository
                .findTopByFinancialStatementIdOrderByCalculationVersionDesc(statement.getId()).orElse(null);
        Assessment assessment = assessmentRepository
                .findTopByFinancialStatementIdOrderByAssessmentVersionDesc(statement.getId()).orElse(null);

        Map<String, FinancialCalculationResult> calcMap = extractCalcMap(calculation);
        Map<String, AssessmentDetail> detailMap = extractDetailMap(assessment);

        return buildCategoryResponses(calcMap, detailMap);
    }

    @Override
    @Transactional(readOnly = true)
    public DashboardVisualAnalyticsResponse getVisualAnalytics(Long userId, String period, Long financialStatementId) {
        log.info("Retrieving visual analytics data for user ID {}", userId);
        Optional<Company> companyOpt = companyRepository.findByUserIdAndDeletedFalse(userId);
        if (companyOpt.isEmpty()) {
            return DashboardVisualAnalyticsResponse.builder()
                    .ratioComparisons(Collections.emptyList())
                    .capitalStructure(null)
                    .categoryOverview(Collections.emptyList())
                    .build();
        }

        Company company = companyOpt.get();
        FinancialStatement statement = resolveStatement(company, period, financialStatementId);
        if (statement == null) {
            return DashboardVisualAnalyticsResponse.builder()
                    .ratioComparisons(Collections.emptyList())
                    .capitalStructure(null)
                    .categoryOverview(Collections.emptyList())
                    .build();
        }

        if (statement.getProcessingStatus() != FinancialStatementStatus.DATA_CONFIRMED) {
            return DashboardVisualAnalyticsResponse.builder()
                    .ratioComparisons(Collections.emptyList())
                    .capitalStructure(extractCapitalStructure(statement, Collections.emptyMap()))
                    .categoryOverview(Collections.emptyList())
                    .build();
        }

        FinancialCalculation calculation = calculationRepository
                .findTopByFinancialStatementIdOrderByCalculationVersionDesc(statement.getId()).orElse(null);
        Assessment assessment = assessmentRepository
                .findTopByFinancialStatementIdOrderByAssessmentVersionDesc(statement.getId()).orElse(null);

        Map<String, FinancialCalculationResult> calcMap = extractCalcMap(calculation);
        Map<String, AssessmentDetail> detailMap = extractDetailMap(assessment);
        List<DashboardCategoryResponse> categories = buildCategoryResponses(calcMap, detailMap);

        return buildVisualAnalytics(calcMap, detailMap, statement, categories);
    }

    @Override
    @Transactional(readOnly = true)
    public DashboardValidationResponse getValidationOverview(Long userId, String period, Long financialStatementId) {
        log.info("Retrieving validation overview for user ID {}", userId);
        Optional<Company> companyOpt = companyRepository.findByUserIdAndDeletedFalse(userId);
        if (companyOpt.isEmpty()) {
            return buildEmptyValidationResponse("NO_COMPANY");
        }

        Company company = companyOpt.get();
        FinancialStatement statement = resolveStatement(company, period, financialStatementId);
        if (statement == null) {
            return buildEmptyValidationResponse("NO_FINANCIAL_STATEMENT");
        }

        ValidationExecution validationExecution = validationExecutionRepository
                .findTopByFinancialStatementIdOrderByExecutedAtDesc(statement.getId()).orElse(null);
        return buildValidationResponse(validationExecution, statement);
    }

    @Override
    @Transactional(readOnly = true)
    public DashboardRiskResponse getRiskOverview(Long userId, String period, Long financialStatementId,
                                                 RiskSeverity severity, RiskCategory category, RiskStatus status) {
        log.info("Retrieving risk overview for user ID {}", userId);
        Optional<Company> companyOpt = companyRepository.findByUserIdAndDeletedFalse(userId);
        if (companyOpt.isEmpty()) {
            return buildEmptyRiskResponse("NO_COMPANY");
        }

        Company company = companyOpt.get();
        FinancialStatement statement = resolveStatement(company, period, financialStatementId);
        if (statement == null) {
            return buildEmptyRiskResponse("NO_FINANCIAL_STATEMENT");
        }

        if (statement.getProcessingStatus() != FinancialStatementStatus.DATA_CONFIRMED) {
            return buildEmptyRiskResponse("STATEMENT_NOT_CONFIRMED");
        }

        RiskAnalysis riskAnalysis = riskAnalysisRepository
                .findTopByFinancialStatementIdOrderByAnalysisVersionDesc(statement.getId()).orElse(null);
        return buildRiskResponse(riskAnalysis, severity, category, status);
    }

    @Override
    @Transactional(readOnly = true)
    public DashboardAICommentaryResponse getAICommentary(Long userId, String period, Long financialStatementId) {
        log.info("Retrieving AI commentary for user ID {}", userId);
        Optional<Company> companyOpt = companyRepository.findByUserIdAndDeletedFalse(userId);
        if (companyOpt.isEmpty()) {
            return buildEmptyAICommentaryResponse("NO_COMPANY");
        }

        Company company = companyOpt.get();
        FinancialStatement statement = resolveStatement(company, period, financialStatementId);
        if (statement == null) {
            return buildEmptyAICommentaryResponse("NO_FINANCIAL_STATEMENT");
        }

        if (statement.getProcessingStatus() != FinancialStatementStatus.DATA_CONFIRMED) {
            return buildEmptyAICommentaryResponse("STATEMENT_NOT_CONFIRMED");
        }

        Assessment assessment = assessmentRepository
                .findTopByFinancialStatementIdOrderByAssessmentVersionDesc(statement.getId()).orElse(null);
        if (assessment == null) {
            return buildEmptyAICommentaryResponse("ASSESSMENT_NOT_AVAILABLE");
        }

        AIAnalysis aiAnalysis = aiAnalysisRepository
                .findTopByAssessmentIdOrderByAnalysisVersionDesc(assessment.getId()).orElse(null);
        return buildAICommentaryResponse(aiAnalysis);
    }

    @Override
    @Transactional(readOnly = true)
    public DashboardTrendResponse getFinancialTrends(Long userId, String fromPeriod, String toPeriod, List<String> ratioCodes) {
        log.info("Retrieving financial trends for user ID {}, fromPeriod: {}, toPeriod: {}", userId, fromPeriod, toPeriod);
        Optional<Company> companyOpt = companyRepository.findByUserIdAndDeletedFalse(userId);
        if (companyOpt.isEmpty()) {
            return DashboardTrendResponse.builder()
                    .companyId(null)
                    .companyName(null)
                    .availablePeriods(Collections.emptyList())
                    .trendData(Collections.emptyList())
                    .build();
        }

        Company company = companyOpt.get();
        List<String> targetCodes = (ratioCodes != null && !ratioCodes.isEmpty())
                ? ratioCodes.stream().map(String::toUpperCase).toList()
                : CORE_KPIS;

        // Fetch all confirmed financial statements of the company ordered by period / id ascending
        Page<FinancialStatement> statementPage = statementRepository.findByCompanyIdWithFilters(
                company.getId(),
                null,
                null,
                FinancialStatementStatus.DATA_CONFIRMED,
                PageRequest.of(0, 100, Sort.by(Sort.Direction.ASC, "fiscalYear", "period", "id"))
        );

        List<FinancialStatement> statements = statementPage.getContent();
        if (statements.isEmpty()) {
            return DashboardTrendResponse.builder()
                    .companyId(company.getId())
                    .companyName(company.getCompanyName())
                    .availablePeriods(Collections.emptyList())
                    .trendData(Collections.emptyList())
                    .build();
        }

        List<String> availablePeriods = new ArrayList<>();
        List<TrendDataPointDTO> trendData = new ArrayList<>();

        for (FinancialStatement stmt : statements) {
            String p = stmt.getPeriod();
            if (p == null || p.isBlank()) p = String.valueOf(stmt.getFiscalYear());

            // Optional range filtering
            if (fromPeriod != null && !fromPeriod.isBlank() && p.compareToIgnoreCase(fromPeriod) < 0) {
                continue;
            }
            if (toPeriod != null && !toPeriod.isBlank() && p.compareToIgnoreCase(toPeriod) > 0) {
                continue;
            }

            if (!availablePeriods.contains(p)) {
                availablePeriods.add(p);
            }

            Optional<FinancialCalculation> calcOpt = calculationRepository
                    .findTopByFinancialStatementIdOrderByCalculationVersionDesc(stmt.getId());

            if (calcOpt.isPresent()) {
                FinancialCalculation calc = calcOpt.get();
                if (calc.getResults() != null) {
                    for (FinancialCalculationResult res : calc.getResults()) {
                        if (res.getRatioCode() != null && targetCodes.contains(res.getRatioCode().toUpperCase())) {
                            trendData.add(TrendDataPointDTO.builder()
                                    .reportingPeriod(p)
                                    .financialStatementId(stmt.getId())
                                    .calculationId(calc.getId())
                                    .ratioCode(res.getRatioCode())
                                    .ratioName(res.getRatioName() != null ? res.getRatioName() : ALL_RATIO_NAMES.get(res.getRatioCode()))
                                    .category(res.getCategory() != null ? res.getCategory().name() : null)
                                    .value(res.getResultValue())
                                    .unit(res.getUnit() != null ? res.getUnit().name() : null)
                                    .calculationStatus(res.getStatus() != null ? res.getStatus().name() : null)
                                    .build());
                        }
                    }
                }
            }
        }

        return DashboardTrendResponse.builder()
                .companyId(company.getId())
                .companyName(company.getCompanyName())
                .availablePeriods(availablePeriods)
                .trendData(trendData)
                .build();
    }

    // ---------------------------------------------------------------------------------------------
    // Helper Methods
    // ---------------------------------------------------------------------------------------------

    private FinancialStatement resolveStatement(Company company, String period, Long statementId) {
        if (statementId != null) {
            return statementRepository.findByIdAndCompanyId(statementId, company.getId())
                    .orElseThrow(() -> new StatementNotFoundException("Financial statement not found with ID: " + statementId + " for your company."));
        }

        if (period != null && !period.isBlank()) {
            Page<FinancialStatement> page = statementRepository.findByCompanyIdWithFilters(
                    company.getId(), null, period.trim(), null,
                    PageRequest.of(0, 1, Sort.by(Sort.Direction.DESC, "id"))
            );
            if (page.hasContent()) {
                return page.getContent().get(0);
            }
        }

        // Try latest confirmed statement first
        Page<FinancialStatement> confirmedPage = statementRepository.findByCompanyIdWithFilters(
                company.getId(), null, null, FinancialStatementStatus.DATA_CONFIRMED,
                PageRequest.of(0, 1, Sort.by(Sort.Direction.DESC, "id"))
        );
        if (confirmedPage.hasContent()) {
            return confirmedPage.getContent().get(0);
        }

        // Fallback to latest statement of any status
        Page<FinancialStatement> anyPage = statementRepository.findByCompanyIdWithFilters(
                company.getId(), null, null, null,
                PageRequest.of(0, 1, Sort.by(Sort.Direction.DESC, "id"))
        );
        return anyPage.hasContent() ? anyPage.getContent().get(0) : null;
    }

    private DashboardContextResponse buildContext(Company company, FinancialStatement statement) {
        return DashboardContextResponse.builder()
                .companyId(company.getId())
                .companyName(company.getCompanyName())
                .taxCode(company.getTaxCode())
                .businessSector(company.getMainBusinessLine())
                .accountingStandard(statement.getAccountingStandard())
                .selectedPeriod(statement.getPeriod())
                .currencyUnit(statement.getUnit() != null ? statement.getUnit() : "VND")
                .financialStatementId(statement.getId())
                .fileName(statement.getFileName())
                .financialStatementProcessingStatus(statement.getProcessingStatus().name())
                .hasCompany(true)
                .hasFinancialStatement(true)
                .dataStatus(statement.getProcessingStatus() == FinancialStatementStatus.DATA_CONFIRMED ? "READY" : statement.getProcessingStatus().name())
                .build();
    }

    private DashboardOverviewResponse buildEmptyCompanyDashboard() {
        DashboardContextResponse context = DashboardContextResponse.builder()
                .hasCompany(false)
                .hasFinancialStatement(false)
                .dataStatus("NO_COMPANY")
                .build();

        DashboardDataStatusDTO statuses = DashboardDataStatusDTO.builder()
                .companyStatus("NO_COMPANY")
                .statementStatus("NO_COMPANY")
                .calculationStatus("NO_COMPANY")
                .validationStatus("NO_COMPANY")
                .assessmentStatus("NO_COMPANY")
                .riskStatus("NO_COMPANY")
                .aiStatus("NO_COMPANY")
                .build();

        return DashboardOverviewResponse.builder()
                .context(context)
                .dataStatuses(statuses)
                .coreKpis(Collections.emptyList())
                .financialRatios(Collections.emptyList())
                .visualAnalytics(DashboardVisualAnalyticsResponse.builder()
                        .ratioComparisons(Collections.emptyList())
                        .capitalStructure(null)
                        .categoryOverview(Collections.emptyList())
                        .build())
                .validation(buildEmptyValidationResponse("NO_COMPANY"))
                .riskOverview(buildEmptyRiskResponse("NO_COMPANY"))
                .aiCommentary(buildEmptyAICommentaryResponse("NO_COMPANY"))
                .build();
    }

    private DashboardOverviewResponse buildEmptyStatementDashboard(Company company) {
        DashboardContextResponse context = DashboardContextResponse.builder()
                .companyId(company.getId())
                .companyName(company.getCompanyName())
                .taxCode(company.getTaxCode())
                .businessSector(company.getMainBusinessLine())
                .hasCompany(true)
                .hasFinancialStatement(false)
                .dataStatus("NO_FINANCIAL_STATEMENT")
                .build();

        DashboardDataStatusDTO statuses = DashboardDataStatusDTO.builder()
                .companyStatus("READY")
                .statementStatus("NO_FINANCIAL_STATEMENT")
                .calculationStatus("NO_FINANCIAL_STATEMENT")
                .validationStatus("NO_FINANCIAL_STATEMENT")
                .assessmentStatus("NO_FINANCIAL_STATEMENT")
                .riskStatus("NO_FINANCIAL_STATEMENT")
                .aiStatus("NO_FINANCIAL_STATEMENT")
                .build();

        return DashboardOverviewResponse.builder()
                .context(context)
                .dataStatuses(statuses)
                .coreKpis(Collections.emptyList())
                .financialRatios(Collections.emptyList())
                .visualAnalytics(DashboardVisualAnalyticsResponse.builder()
                        .ratioComparisons(Collections.emptyList())
                        .capitalStructure(null)
                        .categoryOverview(Collections.emptyList())
                        .build())
                .validation(buildEmptyValidationResponse("NO_FINANCIAL_STATEMENT"))
                .riskOverview(buildEmptyRiskResponse("NO_FINANCIAL_STATEMENT"))
                .aiCommentary(buildEmptyAICommentaryResponse("NO_FINANCIAL_STATEMENT"))
                .build();
    }

    private Map<String, FinancialCalculationResult> extractCalcMap(FinancialCalculation calculation) {
        if (calculation == null || calculation.getResults() == null) {
            return Collections.emptyMap();
        }
        return calculation.getResults().stream()
                .filter(r -> r.getRatioCode() != null)
                .collect(Collectors.toMap(
                        r -> r.getRatioCode().toUpperCase(),
                        Function.identity(),
                        (existing, replacement) -> existing
                ));
    }

    private Map<String, AssessmentDetail> extractDetailMap(Assessment assessment) {
        if (assessment == null || assessment.getDetails() == null) {
            return Collections.emptyMap();
        }
        return assessment.getDetails().stream()
                .filter(d -> d.getRatioCodeSnapshot() != null)
                .collect(Collectors.toMap(
                        d -> d.getRatioCodeSnapshot().toUpperCase(),
                        Function.identity(),
                        (existing, replacement) -> existing
                ));
    }

    private List<DashboardKPIResponse> buildCoreKpis(
            Map<String, FinancialCalculationResult> calcMap,
            Map<String, AssessmentDetail> detailMap
    ) {
        return buildCoreKpis(calcMap, detailMap, Collections.emptyMap());
    }

    private List<DashboardKPIResponse> buildCoreKpis(
            Map<String, FinancialCalculationResult> calcMap,
            Map<String, AssessmentDetail> detailMap,
            Map<String, IndustryThreshold> thresholdMap
    ) {
        List<DashboardKPIResponse> kpis = new ArrayList<>();

        for (String code : CORE_KPIS) {
            FinancialCalculationResult calc = calcMap.get(code);
            AssessmentDetail detail = detailMap.get(code);
            IndustryThreshold indThreshold = thresholdMap.get(code);

            String name = (calc != null && calc.getRatioName() != null)
                    ? calc.getRatioName()
                    : KPI_NAMES.getOrDefault(code, code);

            BigDecimal value = null;
            String unit = null;
            String calcStatus = "CALCULATION_NOT_AVAILABLE";
            String explanation = null;

            if (calc != null) {
                value = calc.getResultValue();
                unit = calc.getUnit() != null ? calc.getUnit().name() : null;
                calcStatus = calc.getStatus() != null ? calc.getStatus().name() : "SUCCESS";
                explanation = calc.getCalculationNote();
            }

            BigDecimal threshold = null;
            String operator = null;
            String evalStatus = "NOT_CONFIGURED";
            BigDecimal safeVal = null;
            BigDecimal warnVal = null;
            BigDecimal benchVal = null;
            String dirStr = null;
            String bandStatus = value == null ? "INSUFFICIENT_DATA" : null;

            if (indThreshold != null && industryService != null) {
                safeVal = indThreshold.getSafeThreshold();
                warnVal = indThreshold.getWarningThreshold();
                benchVal = indThreshold.getIndustryBenchmark();
                dirStr = indThreshold.getDirection() != null ? indThreshold.getDirection().name() : null;
                threshold = safeVal;
                operator = indThreshold.getDirection() == EvaluationDirection.LOWER_IS_BETTER ? "<=" : ">=";
                IndustryService.RatioBandEvaluation bandEval = industryService.evaluateRatioBand(code, value, indThreshold);
                bandStatus = bandEval.band();
                evalStatus = "SAFE".equals(bandStatus) ? "PASS" : (value == null ? "INSUFFICIENT_DATA" : "FAIL");
                explanation = bandEval.explanation();
            } else if (detail != null) {
                threshold = detail.getThresholdValueSnapshot();
                safeVal = detail.getSafeThresholdSnapshot() != null ? detail.getSafeThresholdSnapshot() : threshold;
                warnVal = detail.getWarningThresholdSnapshot();
                benchVal = detail.getIndustryBenchmarkSnapshot();
                bandStatus = detail.getBandStatusSnapshot();
                operator = toOperatorSymbol(detail.getComparisonOperatorSnapshot());
                evalStatus = detail.getEvaluationStatus() != null ? detail.getEvaluationStatus().name() : "NOT_CONFIGURED";
                if (detail.getEvaluationExplanation() != null && !detail.getEvaluationExplanation().isBlank()) {
                    explanation = detail.getEvaluationExplanation();
                }
            } else {
                List<EvaluationCriteria> criteriaList = evaluationCriteriaRepository
                        .findByRatioDefinitionRatioCodeAndIsActiveTrue(code);
                if (!criteriaList.isEmpty()) {
                    EvaluationCriteria ec = criteriaList.get(0);
                    threshold = ec.getThresholdValue();
                    safeVal = threshold;
                    operator = toOperatorSymbol(ec.getComparisonOperator());
                    evalStatus = "NOT_EVALUATED";
                }
            }

            if (value == null && explanation == null) {
                explanation = "Chưa có đủ số liệu BCTC đã xác nhận để tính toán chỉ số này.";
            }

            kpis.add(DashboardKPIResponse.builder()
                    .code(code)
                    .name(name)
                    .value(value)
                    .unit(unit)
                    .calculationStatus(calcStatus)
                    .evaluationStatus(evalStatus)
                    .configuredThreshold(threshold)
                    .comparisonOperator(operator)
                    .explanation(explanation)
                    .safeThreshold(safeVal)
                    .warningThreshold(warnVal)
                    .industryBenchmark(benchVal)
                    .direction(dirStr)
                    .bandStatus(bandStatus)
                    .build());
        }

        return kpis;
    }

    private List<DashboardCategoryResponse> buildCategoryResponses(
            Map<String, FinancialCalculationResult> calcMap,
            Map<String, AssessmentDetail> detailMap
    ) {
        return buildCategoryResponses(calcMap, detailMap, Collections.emptyMap());
    }

    private List<DashboardCategoryResponse> buildCategoryResponses(
            Map<String, FinancialCalculationResult> calcMap,
            Map<String, AssessmentDetail> detailMap,
            Map<String, IndustryThreshold> thresholdMap
    ) {
        List<DashboardCategoryResponse> categories = new ArrayList<>();

        for (Map.Entry<String, List<String>> entry : CATEGORY_RATIOS.entrySet()) {
            String catCode = entry.getKey();
            String catName = CATEGORY_NAMES.getOrDefault(catCode, catCode);
            List<DashboardRatioResponse> ratioResponses = new ArrayList<>();

            for (String code : entry.getValue()) {
                FinancialCalculationResult calc = calcMap.get(code);
                AssessmentDetail detail = detailMap.get(code);
                IndustryThreshold indThreshold = thresholdMap.get(code);

                String name = (calc != null && calc.getRatioName() != null)
                        ? calc.getRatioName()
                        : ALL_RATIO_NAMES.getOrDefault(code, code);

                BigDecimal value = null;
                String unit = null;
                String calcStatus = "CALCULATION_NOT_AVAILABLE";
                String missingExp = null;

                if (calc != null) {
                    value = calc.getResultValue();
                    unit = calc.getUnit() != null ? calc.getUnit().name() : null;
                    calcStatus = calc.getStatus() != null ? calc.getStatus().name() : "SUCCESS";
                    if (value == null) {
                        missingExp = calc.getCalculationNote() != null
                                ? calc.getCalculationNote()
                                : "Chưa có đủ số liệu BCTC để tính toán.";
                    }
                } else {
                    missingExp = "Chưa có số liệu tính toán từ Calculation Engine.";
                }

                BigDecimal threshold = null;
                String operator = null;
                String evalStatus = "NOT_CONFIGURED";
                BigDecimal safeVal = null;
                BigDecimal warnVal = null;
                BigDecimal benchVal = null;
                String dirStr = null;
                Boolean isKeyRatio = null;
                String bandStatus = value == null ? "INSUFFICIENT_DATA" : null;

                if (indThreshold != null && industryService != null) {
                    safeVal = indThreshold.getSafeThreshold();
                    warnVal = indThreshold.getWarningThreshold();
                    benchVal = indThreshold.getIndustryBenchmark();
                    dirStr = indThreshold.getDirection() != null ? indThreshold.getDirection().name() : null;
                    isKeyRatio = indThreshold.getIsKeyRatio();
                    threshold = safeVal;
                    operator = indThreshold.getDirection() == EvaluationDirection.LOWER_IS_BETTER ? "<=" : ">=";
                    IndustryService.RatioBandEvaluation bandEval = industryService.evaluateRatioBand(code, value, indThreshold);
                    bandStatus = bandEval.band();
                    evalStatus = "SAFE".equals(bandStatus) ? "PASS" : (value == null ? "INSUFFICIENT_DATA" : "FAIL");
                } else if (detail != null) {
                    threshold = detail.getThresholdValueSnapshot();
                    safeVal = detail.getSafeThresholdSnapshot() != null ? detail.getSafeThresholdSnapshot() : threshold;
                    warnVal = detail.getWarningThresholdSnapshot();
                    benchVal = detail.getIndustryBenchmarkSnapshot();
                    bandStatus = detail.getBandStatusSnapshot();
                    operator = toOperatorSymbol(detail.getComparisonOperatorSnapshot());
                    evalStatus = detail.getEvaluationStatus() != null ? detail.getEvaluationStatus().name() : "NOT_CONFIGURED";
                } else {
                    List<EvaluationCriteria> criteriaList = evaluationCriteriaRepository
                            .findByRatioDefinitionRatioCodeAndIsActiveTrue(code);
                    if (!criteriaList.isEmpty()) {
                        EvaluationCriteria ec = criteriaList.get(0);
                        threshold = ec.getThresholdValue();
                        safeVal = threshold;
                        operator = toOperatorSymbol(ec.getComparisonOperator());
                        evalStatus = "NOT_EVALUATED";
                    }
                }

                ratioResponses.add(DashboardRatioResponse.builder()
                        .code(code)
                        .name(name)
                        .category(catCode)
                        .categoryDisplayName(catName)
                        .value(value)
                        .unit(unit)
                        .calculationStatus(calcStatus)
                        .evaluationStatus(evalStatus)
                        .threshold(threshold)
                        .comparisonOperator(operator)
                        .missingDataExplanation(missingExp)
                        .safeThreshold(safeVal)
                        .warningThreshold(warnVal)
                        .industryBenchmark(benchVal)
                        .direction(dirStr)
                        .isKeyRatio(isKeyRatio)
                        .bandStatus(bandStatus)
                        .build());
            }

            categories.add(DashboardCategoryResponse.builder()
                    .category(catCode)
                    .displayName(catName)
                    .ratios(ratioResponses)
                    .build());
        }

        return categories;
    }

    private DashboardVisualAnalyticsResponse buildVisualAnalytics(
            Map<String, FinancialCalculationResult> calcMap,
            Map<String, AssessmentDetail> detailMap,
            FinancialStatement statement,
            List<DashboardCategoryResponse> categories
    ) {
        List<RatioComparisonDTO> comparisons = new ArrayList<>();

        for (DashboardCategoryResponse cat : categories) {
            for (DashboardRatioResponse r : cat.getRatios()) {
                comparisons.add(RatioComparisonDTO.builder()
                        .ratioCode(r.getCode())
                        .ratioName(r.getName())
                        .category(r.getCategory())
                        .actualValue(r.getValue())
                        .unit(r.getUnit())
                        .configuredThreshold(r.getThreshold())
                        .comparisonOperator(r.getComparisonOperator())
                        .evaluationStatus(r.getEvaluationStatus())
                        .industryBenchmark(r.getIndustryBenchmark())
                        .benchmarkStatus(r.getIndustryBenchmark() != null ? "CONFIGURED" : "NOT_CONFIGURED")
                        .safeThreshold(r.getSafeThreshold())
                        .warningThreshold(r.getWarningThreshold())
                        .direction(r.getDirection())
                        .isKeyRatio(r.getIsKeyRatio())
                        .bandStatus(r.getBandStatus())
                        .build());
            }
        }

        CapitalStructureDTO capitalStructure = extractCapitalStructure(statement, calcMap);

        return DashboardVisualAnalyticsResponse.builder()
                .ratioComparisons(comparisons)
                .capitalStructure(capitalStructure)
                .categoryOverview(categories)
                .build();
    }

    private CapitalStructureDTO extractCapitalStructure(
            FinancialStatement statement,
            Map<String, FinancialCalculationResult> calcMap
    ) {
        BigDecimal totalAssets = null;
        BigDecimal totalLiabilities = null;
        BigDecimal equity = null;

        if (statement.getItems() != null) {
            for (FinancialStatementItem item : statement.getItems()) {
                String code = item.getCode() != null ? item.getCode().trim() : "";
                String key = item.getKey() != null ? item.getKey().trim().toUpperCase() : "";

                if (totalAssets == null && ("280".equals(code) || "270".equals(code) || "TOTAL_ASSETS".equals(key))) {
                    totalAssets = item.getCurrentValue();
                } else if (totalLiabilities == null && ("300".equals(code) || "TOTAL_LIABILITIES".equals(key))) {
                    totalLiabilities = item.getCurrentValue();
                } else if (equity == null && ("400".equals(code) || "EQUITY".equals(key))) {
                    equity = item.getCurrentValue();
                }
            }
        }

        FinancialCalculationResult debtRatioCalc = calcMap.get("DEBT_RATIO");
        BigDecimal debtRatio = (debtRatioCalc != null && debtRatioCalc.getStatus() == CalculationStatus.SUCCESS)
                ? debtRatioCalc.getResultValue()
                : null;

        FinancialCalculationResult equityRatioCalc = calcMap.get("EQUITY_RATIO");
        BigDecimal equityRatio = (equityRatioCalc != null && equityRatioCalc.getStatus() == CalculationStatus.SUCCESS)
                ? equityRatioCalc.getResultValue()
                : null;

        return CapitalStructureDTO.builder()
                .totalAssets(totalAssets)
                .totalLiabilities(totalLiabilities)
                .equity(equity)
                .unit(statement.getUnit() != null ? statement.getUnit() : "VND")
                .debtRatio(debtRatio)
                .equityRatio(equityRatio)
                .build();
    }

    private DashboardValidationResponse buildValidationResponse(
            ValidationExecution execution,
            FinancialStatement statement
    ) {
        if (execution == null) {
            return buildEmptyValidationResponse("VALIDATION_NOT_AVAILABLE");
        }

        List<ValidationResultItemDTO> resultItems = new ArrayList<>();
        if (execution.getResults() != null) {
            for (ValidationResult vr : execution.getResults()) {
                resultItems.add(ValidationResultItemDTO.builder()
                        .ruleCode(vr.getRuleCodeSnapshot())
                        .ruleName(vr.getRuleNameSnapshot())
                        .category(vr.getCategory() != null ? vr.getCategory().name() : null)
                        .status(vr.getStatus() != null ? vr.getStatus().name() : null)
                        .severity(vr.getSeverity() != null ? vr.getSeverity().name() : null)
                        .expectedValue(vr.getExpectedValue())
                        .actualValue(vr.getActualValue())
                        .differenceValue(vr.getDifferenceValue())
                        .explanation(vr.getExplanation())
                        .sourcePages(vr.getSourcePages())
                        .affectedIndicators(vr.getAffectedIndicators())
                        .build());
            }
        }

        return DashboardValidationResponse.builder()
                .validationId(execution.getId())
                .overallStatus(execution.getExecutionStatus() != null ? execution.getExecutionStatus().name() : "UNKNOWN")
                .accountingStandard(execution.getAccountingStandard() != null ? execution.getAccountingStandard().name() : statement.getAccountingStandard())
                .totalRules(execution.getTotalRules())
                .passedRules(execution.getPassedRules())
                .warningRules(execution.getWarningRules())
                .failedRules(execution.getFailedRules())
                .reviewRequiredRules(execution.getReviewRequiredRules())
                .errorRules(execution.getErrorRules())
                .notApplicableRules(execution.getNotApplicableRules())
                .executedAt(execution.getExecutedAt())
                .results(resultItems)
                .build();
    }

    private DashboardValidationResponse buildEmptyValidationResponse(String status) {
        return DashboardValidationResponse.builder()
                .validationId(null)
                .overallStatus(status)
                .accountingStandard(null)
                .totalRules(0)
                .passedRules(0)
                .warningRules(0)
                .failedRules(0)
                .reviewRequiredRules(0)
                .errorRules(0)
                .notApplicableRules(0)
                .executedAt(null)
                .results(Collections.emptyList())
                .build();
    }

    private DashboardRiskResponse buildRiskResponse(
            RiskAnalysis riskAnalysis,
            RiskSeverity severityFilter,
            RiskCategory categoryFilter,
            RiskStatus statusFilter
    ) {
        if (riskAnalysis == null) {
            return buildEmptyRiskResponse("RISK_ANALYSIS_NOT_AVAILABLE");
        }

        DashboardRiskSummaryDTO summary = DashboardRiskSummaryDTO.builder()
                .totalRisks(riskAnalysis.getTotalRisks())
                .lowRisks(riskAnalysis.getLowRisks())
                .mediumRisks(riskAnalysis.getMediumRisks())
                .highRisks(riskAnalysis.getHighRisks())
                .criticalRisks(riskAnalysis.getCriticalRisks())
                .resolvedRisks(riskAnalysis.getResolvedRisks())
                .notConfiguredCount(riskAnalysis.getNotConfiguredCount())
                .insufficientDataCount(riskAnalysis.getInsufficientDataCount())
                .build();

        List<DashboardIdentifiedRiskDTO> risks = new ArrayList<>();
        if (riskAnalysis.getIdentifiedRisks() != null) {
            for (IdentifiedRisk ir : riskAnalysis.getIdentifiedRisks()) {
                if (severityFilter != null && ir.getSeverity() != severityFilter) {
                    continue;
                }
                if (categoryFilter != null && ir.getRiskCategory() != categoryFilter) {
                    continue;
                }
                if (statusFilter != null && ir.getRiskStatus() != statusFilter) {
                    continue;
                }

                risks.add(DashboardIdentifiedRiskDTO.builder()
                        .riskId(ir.getId())
                        .category(ir.getRiskCategory() != null ? ir.getRiskCategory().name() : null)
                        .title(ir.getRiskTitle())
                        .description(ir.getRiskDescription())
                        .severity(ir.getSeverity() != null ? ir.getSeverity().name() : null)
                        .status(ir.getRiskStatus() != null ? ir.getRiskStatus().name() : null)
                        .evidence(ir.getSourceReference() != null ? ir.getSourceReference() : ir.getPotentialImpact())
                        .relatedRatioCode(ir.getRelatedRatioCode())
                        .actualValue(ir.getActualValue())
                        .thresholdValue(ir.getThresholdValue())
                        .recommendation(ir.getRecommendation())
                        .build());
            }
        }

        return DashboardRiskResponse.builder()
                .riskAnalysisId(riskAnalysis.getId())
                .executionStatus(riskAnalysis.getExecutionStatus() != null ? riskAnalysis.getExecutionStatus().name() : "COMPLETED")
                .summary(summary)
                .identifiedRisks(risks)
                .build();
    }

    private DashboardRiskResponse buildEmptyRiskResponse(String status) {
        DashboardRiskSummaryDTO emptySummary = DashboardRiskSummaryDTO.builder()
                .totalRisks(0)
                .lowRisks(0)
                .mediumRisks(0)
                .highRisks(0)
                .criticalRisks(0)
                .resolvedRisks(0)
                .notConfiguredCount(0)
                .insufficientDataCount(0)
                .build();

        return DashboardRiskResponse.builder()
                .riskAnalysisId(null)
                .executionStatus(status)
                .summary(emptySummary)
                .identifiedRisks(Collections.emptyList())
                .build();
    }

    private DashboardAICommentaryResponse buildAICommentaryResponse(AIAnalysis aiAnalysis) {
        if (aiAnalysis == null) {
            return buildEmptyAICommentaryResponse("AI_ANALYSIS_NOT_AVAILABLE");
        }

        List<DashboardAIStrengthDTO> strengths = new ArrayList<>();
        if (aiAnalysis.getStrengths() != null) {
            for (AIAnalysisStrength s : aiAnalysis.getStrengths()) {
                strengths.add(DashboardAIStrengthDTO.builder()
                        .title(s.getTitle())
                        .description(s.getDescription())
                        .evidence(deserializeEvidence(s.getEvidence()))
                        .build());
            }
        }

        List<DashboardAIRiskDTO> risks = new ArrayList<>();
        if (aiAnalysis.getRisks() != null) {
            for (AIAnalysisRisk r : aiAnalysis.getRisks()) {
                risks.add(DashboardAIRiskDTO.builder()
                        .title(r.getTitle())
                        .description(r.getDescription())
                        .severity(r.getSeverity() != null ? r.getSeverity().name() : null)
                        .category(r.getCategory() != null ? r.getCategory().name() : null)
                        .evidence(deserializeEvidence(r.getEvidence()))
                        .sourceRiskId(r.getSourceRiskId())
                        .build());
            }
        }

        List<DashboardAIRecommendationDTO> recommendations = new ArrayList<>();
        if (aiAnalysis.getRecommendations() != null) {
            for (AIAnalysisRecommendation rec : aiAnalysis.getRecommendations()) {
                recommendations.add(DashboardAIRecommendationDTO.builder()
                        .title(rec.getTitle())
                        .description(rec.getDescription())
                        .priority(rec.getPriority() != null ? rec.getPriority().name() : null)
                        .relatedRiskId(rec.getRelatedRiskId() != null ? rec.getRelatedRiskId() : rec.getRelatedRisk())
                        .build());
            }
        }

        List<String> limitations = new ArrayList<>();
        if (aiAnalysis.getLimitations() != null) {
            for (AIAnalysisLimitation lim : aiAnalysis.getLimitations()) {
                if (lim.getDescription() != null && !lim.getDescription().isBlank()) {
                    limitations.add(lim.getDescription());
                }
            }
        }

        return DashboardAICommentaryResponse.builder()
                .analysisId(aiAnalysis.getId())
                .executiveSummary(aiAnalysis.getExecutiveSummary())
                .strengths(strengths)
                .risks(risks)
                .recommendations(recommendations)
                .limitations(limitations)
                .aiGenerationStatus(aiAnalysis.getStatus() != null ? aiAnalysis.getStatus().name() : null)
                .reviewStatus(aiAnalysis.getReviewStatus() != null ? aiAnalysis.getReviewStatus().name() : null)
                .aiGeneratedComment(aiAnalysis.getAiGeneratedComment())
                .finalComment(aiAnalysis.getFinalComment())
                .generatedAt(aiAnalysis.getCreatedAt())
                .completedAt(aiAnalysis.getCompletedAt())
                .build();
    }

    private DashboardAICommentaryResponse buildEmptyAICommentaryResponse(String status) {
        return DashboardAICommentaryResponse.builder()
                .analysisId(null)
                .executiveSummary(null)
                .strengths(Collections.emptyList())
                .risks(Collections.emptyList())
                .recommendations(Collections.emptyList())
                .limitations(Collections.emptyList())
                .aiGenerationStatus(status)
                .reviewStatus("NOT_AVAILABLE")
                .aiGeneratedComment(null)
                .finalComment(null)
                .generatedAt(null)
                .completedAt(null)
                .build();
    }

    private List<String> deserializeEvidence(String evidenceJson) {
        if (evidenceJson == null || evidenceJson.isBlank()) {
            return Collections.emptyList();
        }
        try {
            return objectMapper.readValue(evidenceJson, new TypeReference<List<String>>() {});
        } catch (Exception e) {
            return List.of(evidenceJson);
        }
    }

    private String toOperatorSymbol(ComparisonOperator operator) {
        if (operator == null) return null;
        return switch (operator) {
            case GREATER_THAN -> ">";
            case GREATER_THAN_OR_EQUAL -> ">=";
            case LESS_THAN -> "<";
            case LESS_THAN_OR_EQUAL -> "<=";
            case EQUAL -> "=";
            case BETWEEN -> "BETWEEN";
        };
    }
}
