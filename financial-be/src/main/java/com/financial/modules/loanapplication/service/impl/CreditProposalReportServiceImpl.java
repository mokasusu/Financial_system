package com.financial.modules.loanapplication.service.impl;

import com.financial.common.exception.LoanApplicationNotFoundException;
import com.financial.common.exception.UnconfirmedStatementException;
import com.financial.modules.aianalysis.entity.*;
import com.financial.modules.aianalysis.repository.AIAnalysisRepository;
import com.financial.modules.assessment.entity.Assessment;
import com.financial.modules.assessment.entity.AssessmentDetail;
import com.financial.modules.assessment.repository.AssessmentRepository;
import com.financial.modules.calculationengine.entity.FinancialCalculation;
import com.financial.modules.calculationengine.entity.FinancialCalculationResult;
import com.financial.modules.calculationengine.enums.CalculationStatus;
import com.financial.modules.calculationengine.repository.FinancialCalculationRepository;
import com.financial.modules.company.enums.CompanyType;
import com.financial.modules.financialindicator.enums.EvaluationDirection;
import com.financial.modules.financialindicator.enums.FinancialUnit;
import com.financial.modules.financialstatement.entity.FinancialStatement;
import com.financial.modules.financialstatement.entity.FinancialStatementItem;
import com.financial.modules.financialstatement.entity.FinancialStatementItemDraft;
import com.financial.modules.financialstatement.enums.FinancialStatementStatus;
import com.financial.modules.financialstatement.enums.FinancialStatementType;
import com.financial.modules.financialstatement.repository.FinancialStatementItemRepository;
import com.financial.modules.financialstatement.repository.FinancialStatementRepository;
import com.financial.modules.industry.entity.IndustryGroup;
import com.financial.modules.industry.entity.IndustryThreshold;
import com.financial.modules.industry.service.IndustryService;
import com.financial.modules.loanapplication.dto.CreditProposalReportResponse;
import com.financial.modules.loanapplication.dto.CreditProposalReportResponse.*;
import com.financial.modules.loanapplication.entity.LoanApplication;
import com.financial.modules.loanapplication.repository.LoanApplicationRepository;
import com.financial.modules.loanapplication.service.CreditProposalReportService;
import com.financial.modules.riskanalysis.entity.IdentifiedRisk;
import com.financial.modules.riskanalysis.entity.RiskAnalysis;
import com.financial.modules.riskanalysis.enums.RiskSeverity;
import com.financial.modules.riskanalysis.repository.RiskAnalysisRepository;
import com.financial.modules.user.entity.User;
import com.financial.modules.user.repository.UserRepository;
import com.financial.modules.validation.entity.ValidationExecution;
import com.financial.modules.validation.entity.ValidationResult;
import com.financial.modules.validation.enums.ValidationStatus;
import com.financial.modules.validation.repository.ValidationExecutionRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.*;

@Slf4j
@Service
@RequiredArgsConstructor
public class CreditProposalReportServiceImpl implements CreditProposalReportService {

    public static final String MISSING_DATA = "Chưa có dữ liệu";

    private static final String DISCLAIMER_TEXT =
            "Hệ thống chỉ đóng vai trò hỗ trợ phân tích tài chính và lập tờ trình đề xuất cấp tín dụng dựa trên BCTC được cung cấp, "
            + "không tự động đưa ra quyết định phê duyệt hoặc từ chối khoản vay. Quyết định cuối cùng thuộc về chuyên viên và cấp có thẩm quyền của ngân hàng.";

    private static final Map<String, String> FORMULA_DISPLAY_VI = Map.ofEntries(
            Map.entry("CURRENT_RATIO", "Tài sản ngắn hạn / Nợ ngắn hạn"),
            Map.entry("QUICK_RATIO", "(Tài sản ngắn hạn - Hàng tồn kho) / Nợ ngắn hạn"),
            Map.entry("CASH_RATIO", "Tiền & Tương đương tiền / Nợ ngắn hạn"),
            Map.entry("DEBT_TO_EQUITY", "Tổng Nợ phải trả / Vốn chủ sở hữu"),
            Map.entry("DEBT_RATIO", "Tổng Nợ phải trả / Tổng Tài sản × 100%"),
            Map.entry("EQUITY_RATIO", "Vốn chủ sở hữu / Tổng Tài sản × 100%"),
            Map.entry("ROA", "Lợi nhuận sau thuế / Tổng Tài sản × 100%"),
            Map.entry("ROE", "Lợi nhuận sau thuế / Vốn chủ sở hữu × 100%"),
            Map.entry("NET_PROFIT_MARGIN", "Lợi nhuận sau thuế / Doanh thu thuần × 100%"),
            Map.entry("GROSS_PROFIT_MARGIN", "Lợi nhuận gộp / Doanh thu thuần × 100%"),
            Map.entry("ASSET_TURNOVER", "Doanh thu thuần / Tổng Tài sản"),
            Map.entry("INVENTORY_TURNOVER", "Giá vốn hàng bán / Hàng tồn kho bình quân"),
            Map.entry("RECEIVABLES_TURNOVER", "Doanh thu thuần / Khoản phải thu ngắn hạn bình quân"),
            Map.entry("PAYABLES_TURNOVER", "Giá vốn hàng bán / Khoản phải trả ngắn hạn bình quân")
    );

    private static final Map<String, List<String>> RATIO_GROUP_CODES = new LinkedHashMap<>();

    static {
        RATIO_GROUP_CODES.put("LIQUIDITY", List.of("CURRENT_RATIO", "QUICK_RATIO", "CASH_RATIO"));
        RATIO_GROUP_CODES.put("SOLVENCY", List.of("DEBT_TO_EQUITY", "DEBT_RATIO", "EQUITY_RATIO"));
        RATIO_GROUP_CODES.put("EFFICIENCY", List.of("ASSET_TURNOVER", "INVENTORY_TURNOVER", "RECEIVABLES_TURNOVER", "PAYABLES_TURNOVER"));
        RATIO_GROUP_CODES.put("PROFITABILITY", List.of("ROA", "ROE", "GROSS_PROFIT_MARGIN", "NET_PROFIT_MARGIN"));
    }

    private static final Map<String, String> RATIO_GROUP_NAMES = Map.of(
            "LIQUIDITY", "Nhóm chỉ số thanh khoản",
            "SOLVENCY", "Nhóm chỉ số đòn bẩy tài chính & Khả năng trả nợ",
            "EFFICIENCY", "Nhóm chỉ số hiệu quả hoạt động",
            "PROFITABILITY", "Nhóm chỉ số khả năng sinh lời"
    );

    private static final Map<String, String> RATIO_VI_NAMES = Map.ofEntries(
            Map.entry("CURRENT_RATIO", "Hệ số thanh toán hiện hành"),
            Map.entry("QUICK_RATIO", "Hệ số thanh toán nhanh"),
            Map.entry("CASH_RATIO", "Hệ số thanh toán tức thời (tiền mặt)"),
            Map.entry("DEBT_TO_EQUITY", "Hệ số nợ trên vốn chủ sở hữu (D/E)"),
            Map.entry("DEBT_RATIO", "Hệ số nợ trên tổng tài sản"),
            Map.entry("EQUITY_RATIO", "Hệ số tự tài trợ (Vốn CSH / Tổng tài sản)"),
            Map.entry("ROA", "Tỷ suất sinh lời trên tổng tài sản (ROA)"),
            Map.entry("ROE", "Tỷ suất sinh lời trên vốn chủ sở hữu (ROE)"),
            Map.entry("NET_PROFIT_MARGIN", "Tỷ suất lợi nhuận ròng (ROS)"),
            Map.entry("GROSS_PROFIT_MARGIN", "Biên lợi nhuận gộp"),
            Map.entry("ASSET_TURNOVER", "Vòng quay tổng tài sản"),
            Map.entry("INVENTORY_TURNOVER", "Vòng quay hàng tồn kho"),
            Map.entry("RECEIVABLES_TURNOVER", "Vòng quay khoản phải thu ngắn hạn"),
            Map.entry("PAYABLES_TURNOVER", "Vòng quay khoản phải trả người bán")
    );

    private final LoanApplicationRepository loanRepository;
    private final FinancialStatementRepository statementRepository;
    private final FinancialStatementItemRepository itemRepository;
    private final FinancialCalculationRepository calculationRepository;
    private final AssessmentRepository assessmentRepository;
    private final ValidationExecutionRepository validationRepository;
    private final RiskAnalysisRepository riskAnalysisRepository;
    private final AIAnalysisRepository aiAnalysisRepository;
    private final IndustryService industryService;
    private final UserRepository userRepository;

    @Override
    @Transactional(readOnly = true)
    public CreditProposalReportResponse generateProposalReport(
            Long userId,
            Long loanApplicationId,
            Long preferredStatementId
    ) {
        LoanApplication loanApp = loanRepository.findByIdAndCreatedByIdAndDeletedFalse(loanApplicationId, userId)
                .orElseThrow(() -> new LoanApplicationNotFoundException(loanApplicationId));

        List<FinancialStatement> allStatements = statementRepository
                .findByLoanApplicationIdAndDeletedFalseOrderByFiscalYearDescCreatedAtDesc(loanApp.getId());

        List<FinancialStatement> confirmedStatements = new ArrayList<>(allStatements.stream()
                .filter(s -> s.getProcessingStatus() == FinancialStatementStatus.DATA_CONFIRMED)
                .toList());

        if (confirmedStatements.isEmpty()) {
            throw new UnconfirmedStatementException(
                    "Hồ sơ vay vốn chưa có Báo cáo Tài chính nào được xác nhận số liệu (DATA_CONFIRMED). Vui lòng hoàn tất rà soát ít nhất 01 kỳ BCTC trước khi xuất Tờ trình."
            );
        }

        // Sort chronologically ascending (oldest -> newest) for multi-period trend table
        confirmedStatements.sort(Comparator
                .comparing((FinancialStatement s) -> s.getFiscalYear() != null ? s.getFiscalYear() : 0)
                .thenComparing(FinancialStatement::getId));

        FinancialStatement primaryStatement = resolvePrimaryStatement(confirmedStatements, preferredStatementId);

        FinancialCalculation calculation = calculationRepository
                .findTopByFinancialStatementIdOrderByCalculationVersionDesc(primaryStatement.getId()).orElse(null);
        Assessment assessment = assessmentRepository
                .findTopByFinancialStatementIdOrderByAssessmentVersionDesc(primaryStatement.getId()).orElse(null);
        ValidationExecution validation = validationRepository
                .findTopByFinancialStatementIdOrderByExecutedAtDesc(primaryStatement.getId()).orElse(null);
        RiskAnalysis riskAnalysis = riskAnalysisRepository
                .findTopByFinancialStatementIdOrderByAnalysisVersionDesc(primaryStatement.getId()).orElse(null);
        AIAnalysis aiAnalysis = assessment != null
                ? aiAnalysisRepository.findTopByAssessmentIdOrderByAnalysisVersionDesc(assessment.getId()).orElse(null)
                : null;

        IndustryGroup ig = loanApp.getIndustryGroup();
        Map<String, IndustryThreshold> thresholdMap = industryService.getEffectiveThresholdMap(ig != null ? ig.getId() : null);

        // 1. General Company Info
        GeneralCompanySection section1 = buildGeneralCompanySection(loanApp, confirmedStatements, primaryStatement);

        // 2. Credit Request Info
        CreditRequestSection section2 = buildCreditRequestSection(loanApp);

        // 3. Financial Condition Analysis (BS, IS, CF, Structure & Multi-Period Comparison)
        Map<String, BigDecimal> latestKeyMap = new HashMap<>();
        FinancialConditionSection section3 = buildFinancialConditionSection(confirmedStatements, primaryStatement, latestKeyMap);

        // 4. Financial Ratios Analysis (with Formulas, Results, Industry Thresholds & Commentary)
        List<RatioGroupSection> section4 = buildRatioGroups(calculation, thresholdMap);

        // 5. Repayment Capacity Assessment
        RepaymentCapacitySection section5 = buildRepaymentCapacity(loanApp, latestKeyMap);

        // 6. Financial Risk Assessment
        FinancialRiskSection section6 = buildFinancialRiskSection(riskAnalysis, validation, section4, section5);

        // 7. Appraisal Conclusion
        AppraisalConclusionSection section7 = buildAppraisalConclusion(assessment, aiAnalysis, section4, section6, loanApp);

        // 8. Credit Proposal
        CreditProposalSection section8 = buildCreditProposalSection(loanApp, aiAnalysis, section6);

        // 9. Signature Block
        User officer = userRepository.findById(userId).orElse(null);
        SignatureSection section9 = buildSignatureSection(officer);

        return CreditProposalReportResponse.builder()
                .loanApplicationId(loanApp.getId())
                .applicationCode(loanApp.getApplicationCode())
                .generatedAt(LocalDateTime.now())
                .activeStatementId(primaryStatement.getId())
                .generalCompanyInfo(section1)
                .creditRequestInfo(section2)
                .financialConditionAnalysis(section3)
                .financialRatioGroups(section4)
                .repaymentCapacityAssessment(section5)
                .financialRiskAssessment(section6)
                .appraisalConclusion(section7)
                .creditProposal(section8)
                .signatureBlock(section9)
                .build();
    }

    private FinancialStatement resolvePrimaryStatement(List<FinancialStatement> confirmed, Long preferredId) {
        if (preferredId != null) {
            for (FinancialStatement s : confirmed) {
                if (s.getId().equals(preferredId)) {
                    return s;
                }
            }
        }
        return confirmed.get(confirmed.size() - 1);
    }

    private GeneralCompanySection buildGeneralCompanySection(
            LoanApplication app,
            List<FinancialStatement> confirmed,
            FinancialStatement primary
    ) {
        List<String> periodNames = new ArrayList<>();
        for (FinancialStatement s : confirmed) {
            periodNames.add(resolveStatementPeriodTitle(s));
        }

        List<String> contacts = new ArrayList<>();
        if (app.getPhone() != null && !app.getPhone().isBlank()) contacts.add("SĐT: " + app.getPhone().trim());
        if (app.getEmail() != null && !app.getEmail().isBlank()) contacts.add("Email: " + app.getEmail().trim());

        String industryGroupName = app.getIndustryGroup() != null ? app.getIndustryGroup().getGroupName() : MISSING_DATA;
        String businessDetail = (app.getBusinessDetail() != null && !app.getBusinessDetail().isBlank())
                ? app.getBusinessDetail().trim()
                : industryGroupName;

        return GeneralCompanySection.builder()
                .companyName(orMissing(app.getCompanyName()))
                .taxCode(orMissing(app.getTaxCode()))
                .industryGroupName(industryGroupName)
                .businessDetail(businessDetail)
                .companyTypeDisplay(formatCompanyType(app.getCompanyType()))
                .legalRepresentative(orMissing(app.getLegalRepresentative()))
                .establishedDateDisplay(app.getEstablishedDate() != null
                        ? app.getEstablishedDate().format(DateTimeFormatter.ofPattern("dd/MM/yyyy"))
                        : MISSING_DATA)
                .address(orMissing(app.getAddress()))
                .contactInfo(contacts.isEmpty() ? MISSING_DATA : String.join(" | ", contacts))
                .analyzedPeriodsSummary(String.join(", ", periodNames))
                .accountingStandard(orMissing(primary.getAccountingStandard()))
                .currencyUnit(primary.getUnit() != null && !primary.getUnit().isBlank() ? primary.getUnit() : "VNĐ")
                .build();
    }

    private CreditRequestSection buildCreditRequestSection(LoanApplication app) {
        return CreditRequestSection.builder()
                .loanPurpose(orMissing(app.getLoanPurpose()))
                .requestedAmount(app.getRequestedAmount())
                .requestedAmountDisplay(app.getRequestedAmount() != null
                        ? formatVnd(app.getRequestedAmount()) + " VNĐ"
                        : MISSING_DATA)
                .loanTermMonths(app.getLoanTermMonths())
                .loanTermDisplay(app.getLoanTermMonths() != null
                        ? app.getLoanTermMonths() + " tháng"
                        : MISSING_DATA)
                .borrowingMethod(orMissing(app.getBorrowingMethod()))
                .repaymentMethod(orMissing(app.getRepaymentMethod()))
                .collateralInfo(orMissing(app.getCollateralInfo()))
                .build();
    }

    private FinancialConditionSection buildFinancialConditionSection(
            List<FinancialStatement> confirmed,
            FinancialStatement primary,
            Map<String, BigDecimal> latestKeyMapOut
    ) {
        boolean multiMode = confirmed.size() >= 2;
        List<String> periodCols = new ArrayList<>();

        Map<Long, List<FinancialStatementItem>> itemsByStmt = new LinkedHashMap<>();
        for (FinancialStatement st : confirmed) {
            itemsByStmt.put(st.getId(), itemRepository.findByFinancialStatementId(st.getId()));
        }

        List<FinancialStatementItem> primaryItems = itemsByStmt.getOrDefault(primary.getId(), Collections.emptyList());
        for (FinancialStatementItem it : primaryItems) {
            BigDecimal cur = activeCurrentValue(it);
            if (it.getKey() != null && cur != null) {
                latestKeyMapOut.put(it.getKey().trim().toUpperCase(), cur);
            }
            if (it.getCode() != null && cur != null) {
                latestKeyMapOut.put("CODE_" + it.getCode().trim(), cur);
            }
        }

        BigDecimal totalAssets = resolveMetric(latestKeyMapOut, "TOTAL_ASSETS", "CODE_270", "CODE_280");
        BigDecimal netRevenue = resolveMetric(latestKeyMapOut, "NET_REVENUE", "CODE_10");

        if (multiMode) {
            for (FinancialStatement st : confirmed) {
                String col = resolveStatementPeriodTitle(st);
                if (periodCols.contains(col)) {
                    col = col + " (#" + st.getId() + ")";
                }
                periodCols.add(col);
            }
        } else {
            String prevLbl = primary.getPreviousPeriodLabel() != null && !primary.getPreviousPeriodLabel().isBlank()
                    ? primary.getPreviousPeriodLabel()
                    : "Số đầu kỳ";
            String curLbl = primary.getCurrentPeriodLabel() != null && !primary.getCurrentPeriodLabel().isBlank()
                    ? primary.getCurrentPeriodLabel()
                    : "Số cuối kỳ";
            periodCols.add(prevLbl);
            periodCols.add(curLbl);
        }

        List<StatementLineAnalysis> bsLines = buildLinesForType(
                FinancialStatementType.BALANCE_SHEET, confirmed, primary, itemsByStmt, periodCols, multiMode, totalAssets
        );
        List<StatementLineAnalysis> isLines = buildLinesForType(
                FinancialStatementType.INCOME_STATEMENT, confirmed, primary, itemsByStmt, periodCols, multiMode, netRevenue
        );
        List<StatementLineAnalysis> cfLines = buildLinesForType(
                FinancialStatementType.CASH_FLOW, confirmed, primary, itemsByStmt, periodCols, multiMode, null
        );

        BigDecimal currentAssets = resolveMetric(latestKeyMapOut, "CURRENT_ASSETS", "CODE_100");
        BigDecimal nonCurrentAssets = (totalAssets != null && currentAssets != null)
                ? totalAssets.subtract(currentAssets)
                : resolveMetric(latestKeyMapOut, "NON_CURRENT_ASSETS", "CODE_200");
        BigDecimal totalLiabilities = resolveMetric(latestKeyMapOut, "TOTAL_LIABILITIES", "CODE_300");
        BigDecimal currentLiabilities = resolveMetric(latestKeyMapOut, "CURRENT_LIABILITIES", "CODE_310");
        BigDecimal equity = resolveMetric(latestKeyMapOut, "EQUITY", "CODE_400");
        BigDecimal grossProfit = resolveMetric(latestKeyMapOut, "GROSS_PROFIT", "CODE_20");
        BigDecimal netProfit = resolveMetric(latestKeyMapOut, "NET_PROFIT", "CODE_60");

        BigDecimal debtPct = safePercent(totalLiabilities, totalAssets);
        BigDecimal equityPct = safePercent(equity, totalAssets);
        BigDecimal curAssetsPct = safePercent(currentAssets, totalAssets);

        StructureChartData chartData = StructureChartData.builder()
                .totalAssets(totalAssets)
                .currentAssets(currentAssets)
                .nonCurrentAssets(nonCurrentAssets)
                .totalLiabilities(totalLiabilities)
                .currentLiabilities(currentLiabilities)
                .equity(equity)
                .netRevenue(netRevenue)
                .grossProfit(grossProfit)
                .netProfit(netProfit)
                .debtPercent(debtPct)
                .equityPercent(equityPct)
                .currentAssetsPercent(curAssetsPct)
                .build();

        List<String> assetCapObs = new ArrayList<>();
        if (totalAssets != null) {
            assetCapObs.add(String.format("Quy mô Tổng tài sản kỳ phân tích đạt %s VNĐ (trong đó Tài sản ngắn hạn chiếm %s).",
                    formatVnd(totalAssets), curAssetsPct != null ? curAssetsPct.toPlainString() + "%" : MISSING_DATA));
        } else {
            assetCapObs.add("Tổng tài sản trên Bảng cân đối kế toán: Chưa có dữ liệu.");
        }
        if (totalLiabilities != null && equity != null) {
            assetCapObs.add(String.format("Cơ cấu nguồn vốn gồm Nợ phải trả %s VNĐ (%s) và Vốn chủ sở hữu %s VNĐ (%s).",
                    formatVnd(totalLiabilities),
                    debtPct != null ? debtPct.toPlainString() + "%" : "N/A",
                    formatVnd(equity),
                    equityPct != null ? equityPct.toPlainString() + "%" : "N/A"));
        }

        List<String> revProfObs = new ArrayList<>();
        if (netRevenue != null) {
            revProfObs.add(String.format("Doanh thu thuần đạt %s VNĐ; Lợi nhuận gộp: %s; Lợi nhuận sau thuế: %s.",
                    formatVnd(netRevenue),
                    grossProfit != null ? formatVnd(grossProfit) + " VNĐ" : MISSING_DATA,
                    netProfit != null ? formatVnd(netProfit) + " VNĐ" : MISSING_DATA));
        } else {
            revProfObs.add("Doanh thu thuần và kết quả hoạt động kinh doanh: Chưa có dữ liệu.");
        }

        List<String> cfObs = new ArrayList<>();
        if (cfLines.isEmpty()) {
            cfObs.add("Báo cáo lưu chuyển tiền tệ: Chưa có dữ liệu trích xuất trong bộ BCTC đầu vào.");
        } else {
            BigDecimal ocf = resolveCashFlowOperating(primaryItems);
            if (ocf != null) {
                cfObs.add(String.format("Lưu chuyển tiền thuần từ hoạt động kinh doanh đạt %s VNĐ (%s).",
                        formatVnd(ocf),
                        ocf.compareTo(BigDecimal.ZERO) >= 0 ? "Dòng tiền kinh doanh dương" : "Dòng tiền kinh doanh âm - cần lưu ý thanh khoản"));
            } else {
                cfObs.add("Đã ghi nhận " + cfLines.size() + " chỉ tiêu trên Báo cáo lưu chuyển tiền tệ.");
            }
        }

        return FinancialConditionSection.builder()
                .multiStatementMode(multiMode)
                .periodColumns(periodCols)
                .balanceSheetItems(bsLines)
                .incomeStatementItems(isLines)
                .cashFlowStatementItems(cfLines)
                .capitalAndAssetChart(chartData)
                .assetAndCapitalObservations(assetCapObs)
                .revenueAndProfitObservations(revProfObs)
                .cashFlowAndTrendObservations(cfObs)
                .build();
    }

    private List<StatementLineAnalysis> buildLinesForType(
            FinancialStatementType type,
            List<FinancialStatement> confirmed,
            FinancialStatement primary,
            Map<Long, List<FinancialStatementItem>> itemsByStmt,
            List<String> periodCols,
            boolean multiMode,
            BigDecimal denominatorForStructure
    ) {
        List<FinancialStatementItem> baseList = itemsByStmt.getOrDefault(primary.getId(), Collections.emptyList())
                .stream()
                .filter(i -> i.getStatementType() == type)
                .toList();

        List<StatementLineAnalysis> rows = new ArrayList<>();
        for (FinancialStatementItem pItem : baseList) {
            Map<String, BigDecimal> periodValues = new LinkedHashMap<>();
            BigDecimal firstVal;
            BigDecimal lastVal;

            if (multiMode) {
                for (int idx = 0; idx < confirmed.size(); idx++) {
                    FinancialStatement st = confirmed.get(idx);
                    String colLabel = periodCols.get(idx);
                    FinancialStatementItem matched = findMatchingItem(itemsByStmt.get(st.getId()), pItem);
                    periodValues.put(colLabel, matched != null ? activeCurrentValue(matched) : null);
                }
                firstVal = periodValues.get(periodCols.get(0));
                lastVal = periodValues.get(periodCols.get(periodCols.size() - 1));
            } else {
                firstVal = activePreviousValue(pItem);
                lastVal = activeCurrentValue(pItem);
                periodValues.put(periodCols.get(0), firstVal);
                periodValues.put(periodCols.get(1), lastVal);
            }

            BigDecimal absDiff = (firstVal != null && lastVal != null) ? lastVal.subtract(firstVal) : null;
            BigDecimal pctDiff = safeChangePercent(firstVal, lastVal);
            BigDecimal propPct = safePercent(lastVal, denominatorForStructure);

            String fluctText = MISSING_DATA;
            if (absDiff != null) {
                if (absDiff.compareTo(BigDecimal.ZERO) == 0) {
                    fluctText = "Không đổi";
                } else {
                    String prefix = absDiff.compareTo(BigDecimal.ZERO) > 0 ? "Tăng " : "Giảm ";
                    fluctText = prefix + formatVnd(absDiff.abs())
                            + (pctDiff != null ? " (" + (pctDiff.compareTo(BigDecimal.ZERO) > 0 ? "+" : "") + pctDiff.toPlainString() + "%)" : "");
                }
            }

            rows.add(StatementLineAnalysis.builder()
                    .code(pItem.getCode())
                    .key(pItem.getKey())
                    .label(pItem.getLabel() != null ? pItem.getLabel() : pItem.getRawLabel())
                    .periodValues(periodValues)
                    .baseValue(firstVal)
                    .latestValue(lastVal)
                    .absoluteChange(absDiff)
                    .percentageChange(pctDiff)
                    .structureProportionPercent(propPct)
                    .fluctuationText(fluctText)
                    .build());
        }
        return rows;
    }

    private List<RatioGroupSection> buildRatioGroups(
            FinancialCalculation calculation,
            Map<String, IndustryThreshold> thresholdMap
    ) {
        Map<String, FinancialCalculationResult> calcMap = new HashMap<>();
        if (calculation != null && calculation.getResults() != null) {
            for (FinancialCalculationResult r : calculation.getResults()) {
                if (r.getRatioCode() != null) {
                    calcMap.put(r.getRatioCode().toUpperCase(), r);
                }
            }
        }

        List<RatioGroupSection> groups = new ArrayList<>();
        for (Map.Entry<String, List<String>> entry : RATIO_GROUP_CODES.entrySet()) {
            String gCode = entry.getKey();
            List<RatioAnalysisRow> rows = new ArrayList<>();

            for (String rCode : entry.getValue()) {
                FinancialCalculationResult calc = calcMap.get(rCode);
                IndustryThreshold threshold = thresholdMap.get(rCode);
                BigDecimal rawVal = (calc != null && calc.getStatus() == CalculationStatus.SUCCESS)
                        ? calc.getResultValue()
                        : null;

                IndustryService.RatioBandEvaluation bandEval = industryService.evaluateRatioBand(rCode, rawVal, threshold);
                FinancialUnit unit = threshold != null ? threshold.getUnit()
                        : (calc != null ? calc.getUnit() : FinancialUnit.TIMES);
                String unitSuffix = unit == FinancialUnit.PERCENT ? "%" : " lần";

                String formattedVal = bandEval.normalizedValue() != null
                        ? bandEval.normalizedValue().setScale(2, RoundingMode.HALF_UP).toPlainString() + (unit == FinancialUnit.PERCENT ? "%" : "x")
                        : MISSING_DATA;

                rows.add(RatioAnalysisRow.builder()
                        .ratioCode(rCode)
                        .ratioName(RATIO_VI_NAMES.getOrDefault(rCode, rCode))
                        .formulaDisplay(FORMULA_DISPLAY_VI.getOrDefault(rCode, rCode))
                        .calculatedValue(rawVal)
                        .normalizedValue(bandEval.normalizedValue())
                        .formattedValue(formattedVal)
                        .unitDisplay(unitSuffix.trim())
                        .safeThreshold(threshold != null ? threshold.getSafeThreshold() : null)
                        .warningThreshold(threshold != null ? threshold.getWarningThreshold() : null)
                        .industryBenchmark(threshold != null ? threshold.getIndustryBenchmark() : null)
                        .direction(threshold != null && threshold.getDirection() != null ? threshold.getDirection().name() : EvaluationDirection.HIGHER_IS_BETTER.name())
                        .isKeyRatio(threshold != null ? threshold.getIsKeyRatio() : false)
                        .bandStatus(bandEval.band())
                        .bandLabel(bandEval.vietnameseLabel())
                        .commentary(bandEval.explanation())
                        .build());
            }

            groups.add(RatioGroupSection.builder()
                    .groupCode(gCode)
                    .groupName(RATIO_GROUP_NAMES.getOrDefault(gCode, gCode))
                    .ratios(rows)
                    .build());
        }
        return groups;
    }

    private RepaymentCapacitySection buildRepaymentCapacity(
            LoanApplication loanApp,
            Map<String, BigDecimal> latestKeyMap
    ) {
        BigDecimal ocf = resolveMetric(latestKeyMap, "OPERATING_CASH_FLOW", "NET_CASH_FROM_OPERATING", "CODE_20_CF");
        BigDecimal netProfit = resolveMetric(latestKeyMap, "NET_PROFIT", "CODE_60");
        BigDecimal cash = resolveMetric(latestKeyMap, "CASH_AND_EQUIVALENTS", "CODE_110");
        BigDecimal curLiab = resolveMetric(latestKeyMap, "CURRENT_LIABILITIES", "CODE_310");
        BigDecimal equity = resolveMetric(latestKeyMap, "EQUITY", "CODE_400");
        BigDecimal totalAssets = resolveMetric(latestKeyMap, "TOTAL_ASSETS", "CODE_270", "CODE_280");
        BigDecimal reqAmount = loanApp.getRequestedAmount();

        BigDecimal ocfToCurLiab = safeDivide(ocf, curLiab, 2);
        BigDecimal loanToEquityPct = safePercent(reqAmount, equity);
        BigDecimal loanToAssetsPct = safePercent(reqAmount, totalAssets);

        String cfComment;
        if (ocf != null) {
            cfComment = ocf.compareTo(BigDecimal.ZERO) > 0
                    ? String.format("Lưu chuyển tiền thuần từ HĐKD đạt dương %s VNĐ, cho thấy hoạt động cốt lõi tạo ra dòng tiền thực phục vụ nghĩa vụ tài chính.", formatVnd(ocf))
                    : String.format("Lưu chuyển tiền thuần từ HĐKD đạt %s VNĐ (âm/thấp), doanh nghiệp cần kiểm soát chặt kỳ thu tiền và dòng tiền trả nợ ngắn hạn.", formatVnd(ocf));
        } else if (netProfit != null) {
            cfComment = String.format("BCTC đầu vào chưa có chỉ tiêu Lưu chuyển tiền thuần từ HĐKD; Lợi nhuận sau thuế kỳ phân tích đạt %s VNĐ.", formatVnd(netProfit));
        } else {
            cfComment = "Chưa có dữ liệu dòng tiền hoạt động kinh doanh và lợi nhuận sau thuế để đánh giá khả năng tạo tiền.";
        }

        String obligationComment;
        if (cash != null && curLiab != null && curLiab.compareTo(BigDecimal.ZERO) > 0) {
            BigDecimal cashCover = safeDivide(cash, curLiab, 2);
            obligationComment = String.format("Tiền & tương đương tiền hiện có đạt %s VNĐ so với Nợ ngắn hạn %s VNĐ (đáp ứng tức thời %s lần nợ ngắn hạn).",
                    formatVnd(cash), formatVnd(curLiab), cashCover != null ? cashCover.toPlainString() : "0");
        } else {
            obligationComment = "Chưa đủ dữ liệu chi tiết về Tiền tương đương tiền và Nợ ngắn hạn.";
        }

        String dscComment;
        if (reqAmount != null && equity != null && equity.compareTo(BigDecimal.ZERO) > 0) {
            dscComment = String.format("Quy mô khoản vay đề nghị (%s VNĐ) tương đương %s%% Vốn chủ sở hữu hiện tại (%s VNĐ)%s.",
                    formatVnd(reqAmount),
                    loanToEquityPct != null ? loanToEquityPct.toPlainString() : "N/A",
                    formatVnd(equity),
                    loanToAssetsPct != null ? " và bằng " + loanToAssetsPct.toPlainString() + "% Tổng tài sản" : "");
        } else if (reqAmount == null) {
            dscComment = "Số tiền đề nghị vay: Chưa có dữ liệu đầu vào nên chưa đối chiếu tỷ lệ khoản vay trên Vốn chủ sở hữu.";
        } else {
            dscComment = "Vốn chủ sở hữu âm hoặc bằng 0, mức độ tự chủ tài chính đối với khoản vay mới ở mức rủi ro cao.";
        }

        return RepaymentCapacitySection.builder()
                .operatingCashFlow(ocf)
                .operatingCashFlowDisplay(ocf != null ? formatVnd(ocf) + " VNĐ" : MISSING_DATA)
                .netProfitAfterTax(netProfit)
                .netProfitDisplay(netProfit != null ? formatVnd(netProfit) + " VNĐ" : MISSING_DATA)
                .cashAndEquivalents(cash)
                .currentLiabilities(curLiab)
                .equity(equity)
                .ocfToCurrentLiabilities(ocfToCurLiab)
                .requestedLoanToEquityPercent(loanToEquityPct)
                .requestedLoanToAssetsPercent(loanToAssetsPct)
                .cashFlowGenerationComment(cfComment)
                .shortTermObligationComment(obligationComment)
                .debtServiceCoverageComment(dscComment)
                .build();
    }

    private FinancialRiskSection buildFinancialRiskSection(
            RiskAnalysis riskAnalysis,
            ValidationExecution validation,
            List<RatioGroupSection> ratioGroups,
            RepaymentCapacitySection repayment
    ) {
        List<RiskItemRow> items = new ArrayList<>();
        int highCount = 0;
        int medCount = 0;
        int lowCount = 0;

        // Include Danger/Warning industry ratios as concrete risk items
        for (RatioGroupSection group : ratioGroups) {
            for (RatioAnalysisRow r : group.getRatios()) {
                if ("DANGER".equals(r.getBandStatus())) {
                    highCount++;
                    items.add(RiskItemRow.builder()
                            .riskAspect(group.getGroupName())
                            .title("Cảnh báo ngưỡng ngành: " + r.getRatioName())
                            .severityCode("HIGH")
                            .severityLabel("RỦI RO CAO")
                            .basisAndEvidence(r.getCommentary())
                            .controlMeasure("Rà soát chi tiết khoản mục cấu thành chỉ số " + r.getRatioName() + " và yêu cầu biện pháp đảm bảo/kiểm soát dòng tiền phù hợp.")
                            .build());
                } else if ("WARNING".equals(r.getBandStatus())) {
                    medCount++;
                    items.add(RiskItemRow.builder()
                            .riskAspect(group.getGroupName())
                            .title("Lưu ý theo chuẩn ngành: " + r.getRatioName())
                            .severityCode("MEDIUM")
                            .severityLabel("TRUNG BÌNH")
                            .basisAndEvidence(r.getCommentary())
                            .controlMeasure("Theo dõi định kỳ biến động chỉ số " + r.getRatioName() + " qua các kỳ tiếp theo.")
                            .build());
                }
            }
        }

        // Include accounting validation failures if any
        int valPassed = validation != null && validation.getPassedRules() != null ? validation.getPassedRules() : 0;
        int valTotal = validation != null && validation.getTotalRules() != null ? validation.getTotalRules() : 0;
        if (validation != null && validation.getResults() != null) {
            for (ValidationResult vr : validation.getResults()) {
                if (vr.getStatus() == ValidationStatus.FAIL || vr.getStatus() == ValidationStatus.WARNING) {
                    boolean isFail = vr.getStatus() == ValidationStatus.FAIL;
                    if (isFail) highCount++; else medCount++;
                    items.add(RiskItemRow.builder()
                            .riskAspect("Chất lượng & Cân đối kế toán")
                            .title(vr.getRuleNameSnapshot())
                            .severityCode(isFail ? "HIGH" : "MEDIUM")
                            .severityLabel(isFail ? "RỦI RO CAO" : "TRUNG BÌNH")
                            .basisAndEvidence(vr.getExplanation())
                            .controlMeasure("Đối chiếu lại chứng từ BCTC gốc và thuyết minh báo cáo tài chính.")
                            .build());
                }
            }
        }

        // Supplement from RiskAnalysis engine if non-duplicate
        if (riskAnalysis != null && riskAnalysis.getIdentifiedRisks() != null && items.isEmpty()) {
            for (IdentifiedRisk ir : riskAnalysis.getIdentifiedRisks()) {
                RiskSeverity sev = ir.getSeverity();
                if (sev == RiskSeverity.CRITICAL || sev == RiskSeverity.HIGH) highCount++;
                else if (sev == RiskSeverity.MEDIUM) medCount++;
                else lowCount++;

                items.add(RiskItemRow.builder()
                        .riskAspect(ir.getRiskCategory() != null ? ir.getRiskCategory().name() : "Rủi ro tài chính")
                        .title(ir.getRiskTitle())
                        .severityCode(sev != null ? sev.name() : "LOW")
                        .severityLabel(sev == RiskSeverity.CRITICAL || sev == RiskSeverity.HIGH ? "RỦI RO CAO" : (sev == RiskSeverity.MEDIUM ? "TRUNG BÌNH" : "THẤP"))
                        .basisAndEvidence(ir.getRiskDescription())
                        .controlMeasure(ir.getRecommendation() != null ? ir.getRecommendation() : "Theo dõi định kỳ.")
                        .build());
            }
        }

        if (items.isEmpty()) {
            lowCount = 1;
            items.add(RiskItemRow.builder()
                    .riskAspect("Tổng quan các nhóm chỉ số")
                    .title("Chưa phát hiện chỉ số vi phạm mốc cảnh báo đỏ của nhóm ngành")
                    .severityCode("LOW")
                    .severityLabel("RỦI RO THẤP")
                    .basisAndEvidence("Các chỉ số đã tính toán đều nằm trong vùng An toàn so với ngưỡng chuẩn ngành và đạt cân đối kế toán.")
                    .controlMeasure("Duy trì giám sát định kỳ sau giải ngân theo quy định tín dụng.")
                    .build());
        }

        String overallLevel = highCount >= 2 ? "CAO" : (highCount == 1 || medCount >= 2 ? "TRUNG BÌNH" : "THẤP");

        return FinancialRiskSection.builder()
                .overallRiskLevel(overallLevel)
                .totalIdentifiedRisks(items.size())
                .highOrCriticalCount(highCount)
                .mediumCount(medCount)
                .lowCount(lowCount)
                .accountingValidationPassed(valPassed)
                .accountingValidationTotal(valTotal)
                .riskItems(items)
                .build();
    }

    private AppraisalConclusionSection buildAppraisalConclusion(
            Assessment assessment,
            AIAnalysis aiAnalysis,
            List<RatioGroupSection> ratioGroups,
            FinancialRiskSection riskSection,
            LoanApplication loanApp
    ) {
        BigDecimal score = assessment != null ? assessment.getOverallScore() : null;
        String classification = (assessment != null && assessment.getHealthClassification() != null)
                ? assessment.getHealthClassification().getDisplayName()
                : MISSING_DATA;

        List<String> strengths = new ArrayList<>();
        List<String> limitations = new ArrayList<>();
        List<String> warnings = new ArrayList<>();

        if (aiAnalysis != null) {
            if (aiAnalysis.getStrengths() != null) {
                for (AIAnalysisStrength s : aiAnalysis.getStrengths()) {
                    strengths.add(s.getTitle() + ": " + s.getDescription());
                }
            }
            if (aiAnalysis.getLimitations() != null) {
                for (AIAnalysisLimitation l : aiAnalysis.getLimitations()) {
                    limitations.add(l.getDescription());
                }
            }
            if (aiAnalysis.getRisks() != null) {
                for (AIAnalysisRisk r : aiAnalysis.getRisks()) {
                    warnings.add(r.getTitle() + ": " + r.getDescription());
                }
            }
        }

        // Data-driven fallback if AI was not run yet
        if (strengths.isEmpty()) {
            for (RatioGroupSection g : ratioGroups) {
                for (RatioAnalysisRow r : g.getRatios()) {
                    if ("SAFE".equals(r.getBandStatus())) {
                        strengths.add(r.getRatioName() + " đạt " + r.getFormattedValue() + " — đáp ứng ngưỡng an toàn ngành.");
                    }
                }
            }
        }
        if (warnings.isEmpty()) {
            for (RiskItemRow ri : riskSection.getRiskItems()) {
                if (!"LOW".equals(ri.getSeverityCode())) {
                    warnings.add(ri.getTitle() + " (" + ri.getBasisAndEvidence() + ")");
                }
            }
        }
        if (loanApp.getRequestedAmount() == null || loanApp.getLoanPurpose() == null || loanApp.getRepaymentMethod() == null) {
            limitations.add("Một số thông tin đề nghị cấp tín dụng (số tiền vay / mục đích / phương thức trả nợ) chưa được cung cấp đầy đủ trong hồ sơ.");
        }

        String summary = (aiAnalysis != null && aiAnalysis.getFinalComment() != null && !aiAnalysis.getFinalComment().isBlank())
                ? aiAnalysis.getFinalComment()
                : (aiAnalysis != null && aiAnalysis.getExecutiveSummary() != null && !aiAnalysis.getExecutiveSummary().isBlank()
                        ? aiAnalysis.getExecutiveSummary()
                        : String.format("Doanh nghiệp %s thuộc nhóm ngành '%s' có mức rủi ro tài chính tổng thể ở mức %s%s.",
                                loanApp.getCompanyName(),
                                loanApp.getIndustryGroup() != null ? loanApp.getIndustryGroup().getGroupName() : "Đa ngành",
                                riskSection.getOverallRiskLevel(),
                                score != null ? " (Điểm sức khỏe tài chính: " + score.toPlainString() + "/100 - " + classification + ")" : ""));

        List<String> considerations = List.of(
                "Đối chiếu số liệu BCTC đã bóc tách với tờ khai thuế quyết toán và sao kê tài khoản ngân hàng thực tế của doanh nghiệp.",
                "Đánh giá tính pháp lý, thanh khoản và tỷ lệ cho vay trên giá trị tài sản bảo đảm (LTV) trước khi trình cấp thẩm quyền.",
                "Kiểm tra tình trạng quan hệ tín dụng hiện hữu tại CIC của doanh nghiệp và người đại diện theo pháp luật."
        );

        return AppraisalConclusionSection.builder()
                .overallHealthScore(score)
                .healthClassificationDisplay(classification)
                .executiveSummary(summary)
                .strengths(strengths.isEmpty() ? List.of("Chưa ghi nhận điểm mạnh nổi bật vượt chuẩn ngành.") : strengths)
                .limitationsAndWeaknesses(limitations.isEmpty() ? List.of("Không ghi nhận thiếu hụt trọng yếu trên bộ chỉ tiêu BCTC đã xác nhận.") : limitations)
                .earlyWarningSignals(warnings.isEmpty() ? List.of("Chưa phát hiện dấu hiệu cảnh báo sớm nghiêm trọng trên bộ tỷ số tài chính.") : warnings)
                .creditConsiderations(considerations)
                .build();
    }

    private CreditProposalSection buildCreditProposalSection(
            LoanApplication loanApp,
            AIAnalysis aiAnalysis,
            FinancialRiskSection riskSection
    ) {
        List<String> sysRecs = new ArrayList<>();
        if (aiAnalysis != null && aiAnalysis.getRecommendations() != null) {
            for (AIAnalysisRecommendation rec : aiAnalysis.getRecommendations()) {
                sysRecs.add(rec.getTitle() + ": " + rec.getDescription());
            }
        }
        if (sysRecs.isEmpty()) {
            sysRecs.add("Yêu cầu doanh nghiệp cam kết chuyển dòng tiền doanh thu qua tài khoản thanh toán mở tại Ngân hàng để kiểm soát nguồn trả nợ.");
            sysRecs.add("Giải ngân trực tiếp cho nhà cung cấp / đối tác thụ hưởng kèm hóa đơn GTGT và hợp đồng kinh tế hợp lệ phù hợp mục đích vay vốn.");
            if ("CAO".equals(riskSection.getOverallRiskLevel()) || "TRUNG BÌNH".equals(riskSection.getOverallRiskLevel())) {
                sysRecs.add("Áp dụng điều kiện bảo đảm tiền vay đầy đủ và giám sát chặt các chỉ số thanh khoản, công nợ định kỳ hàng quý.");
            }
        }

        List<String> controlConds = List.of(
                "Kiểm tra mục đích sử dụng vốn vay trước, trong và sau giải ngân theo quy định nội bộ.",
                "Yêu cầu cung cấp BCTC định kỳ và báo cáo tình hình hàng tồn kho / khoản phải thu trong suốt thời gian duy trì khoản vay."
        );

        return CreditProposalSection.builder()
                .systemRecommendations(sysRecs)
                .analystCommentary(orMissing(loanApp.getAnalystNotes()))
                .suggestedControlConditions(controlConds)
                .decisionSupportDisclaimer(DISCLAIMER_TEXT)
                .build();
    }

    private SignatureSection buildSignatureSection(User officer) {
        LocalDate today = LocalDate.now();
        String dateStr = String.format("Ngày %02d tháng %02d năm %d",
                today.getDayOfMonth(), today.getMonthValue(), today.getYear());

        return SignatureSection.builder()
                .reportDateDisplay(dateStr)
                .preparedByTitle("CHUYÊN VIÊN LẬP BÁO CÁO")
                .preparedByName(officer != null && officer.getFullName() != null ? officer.getFullName() : "")
                .reviewerTitle("NGƯỜI KIỂM SOÁT")
                .approverTitle("CẤP CÓ THẨM QUYỀN PHÊ DUYỆT")
                .build();
    }

    // --- Helpers ---

    private FinancialStatementItem findMatchingItem(List<FinancialStatementItem> items, FinancialStatementItem target) {
        if (items == null) return null;
        for (FinancialStatementItem it : items) {
            if (it.getStatementType() != target.getStatementType()) continue;
            if (target.getCode() != null && target.getCode().equalsIgnoreCase(it.getCode())) {
                return it;
            }
            if (target.getKey() != null && target.getKey().equalsIgnoreCase(it.getKey())) {
                return it;
            }
        }
        return null;
    }

    private BigDecimal resolveCashFlowOperating(List<FinancialStatementItem> items) {
        for (FinancialStatementItem it : items) {
            if (it.getStatementType() == FinancialStatementType.CASH_FLOW) {
                String code = it.getCode() != null ? it.getCode().trim() : "";
                String key = it.getKey() != null ? it.getKey().trim().toUpperCase() : "";
                if ("20".equals(code) || key.contains("OPERATING")) {
                    return activeCurrentValue(it);
                }
            }
        }
        return null;
    }

    private BigDecimal activeCurrentValue(FinancialStatementItem item) {
        if (item == null) return null;
        FinancialStatementItemDraft d = item.getDraft();
        return (d != null && d.getCurrentValue() != null) ? d.getCurrentValue() : item.getCurrentValue();
    }

    private BigDecimal activePreviousValue(FinancialStatementItem item) {
        if (item == null) return null;
        FinancialStatementItemDraft d = item.getDraft();
        return (d != null && d.getPreviousValue() != null) ? d.getPreviousValue() : item.getPreviousValue();
    }

    private BigDecimal resolveMetric(Map<String, BigDecimal> map, String... keys) {
        for (String k : keys) {
            if (map.containsKey(k) && map.get(k) != null) {
                return map.get(k);
            }
        }
        return null;
    }

    private BigDecimal safeDivide(BigDecimal num, BigDecimal den, int scale) {
        if (num == null || den == null || den.compareTo(BigDecimal.ZERO) == 0) {
            return null;
        }
        return num.divide(den, MathContext.DECIMAL128).setScale(scale, RoundingMode.HALF_UP);
    }

    private BigDecimal safePercent(BigDecimal part, BigDecimal total) {
        if (part == null || total == null || total.compareTo(BigDecimal.ZERO) == 0) {
            return null;
        }
        return part.divide(total, MathContext.DECIMAL128)
                .multiply(BigDecimal.valueOf(100))
                .setScale(2, RoundingMode.HALF_UP);
    }

    private BigDecimal safeChangePercent(BigDecimal base, BigDecimal latest) {
        if (base == null || latest == null || base.compareTo(BigDecimal.ZERO) == 0) {
            return null;
        }
        return latest.subtract(base)
                .divide(base.abs(), MathContext.DECIMAL128)
                .multiply(BigDecimal.valueOf(100))
                .setScale(2, RoundingMode.HALF_UP);
    }

    private String resolveStatementPeriodTitle(FinancialStatement st) {
        if (st.getFiscalYear() != null) {
            return "Năm " + st.getFiscalYear();
        }
        if (st.getCurrentPeriodLabel() != null && !st.getCurrentPeriodLabel().isBlank()) {
            return st.getCurrentPeriodLabel();
        }
        if (st.getPeriod() != null && !st.getPeriod().isBlank() && !"current".equalsIgnoreCase(st.getPeriod())) {
            return st.getPeriod();
        }
        return st.getFileName() != null ? st.getFileName() : ("Kỳ #" + st.getId());
    }

    private String formatCompanyType(CompanyType type) {
        if (type == null) return MISSING_DATA;
        return switch (type) {
            case JOINT_STOCK_COMPANY -> "Công ty Cổ phần";
            case SINGLE_MEMBER_LIMITED_LIABILITY_COMPANY -> "Công ty TNHH Một thành viên";
            case MULTI_MEMBER_LIMITED_LIABILITY_COMPANY -> "Công ty TNHH Hai thành viên trở lên";
            case PARTNERSHIP_COMPANY -> "Công ty Hợp danh";
            case PRIVATE_ENTERPRISE -> "Doanh nghiệp Tư nhân";
            case OTHER -> "Loại hình khác";
        };
    }

    private String formatVnd(BigDecimal amount) {
        if (amount == null) return MISSING_DATA;
        DecimalFormatSymbols symbols = new DecimalFormatSymbols(Locale.forLanguageTag("vi-VN"));
        symbols.setGroupingSeparator('.');
        symbols.setDecimalSeparator(',');
        DecimalFormat df = new DecimalFormat("#,##0.##", symbols);
        return df.format(amount);
    }

    private String orMissing(String val) {
        return (val != null && !val.isBlank()) ? val.trim() : MISSING_DATA;
    }
}
