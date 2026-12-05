package com.financial.modules.loanapplication.dto;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@Schema(description = "Dữ liệu tổng hợp toàn diện 9 mục cho Báo cáo Phân tích Tài chính & Tờ trình Đề xuất Cấp tín dụng (PDF)")
public class CreditProposalReportResponse {

    private Long loanApplicationId;
    private String applicationCode;
    private LocalDateTime generatedAt;
    private Long activeStatementId;

    // 1. Thông tin chung về doanh nghiệp
    private GeneralCompanySection generalCompanyInfo;

    // 2. Thông tin đề nghị cấp tín dụng
    private CreditRequestSection creditRequestInfo;

    // 3. Phân tích tình hình tài chính doanh nghiệp
    private FinancialConditionSection financialConditionAnalysis;

    // 4. Phân tích các chỉ số tài chính
    private List<RatioGroupSection> financialRatioGroups;

    // 5. Đánh giá khả năng trả nợ
    private RepaymentCapacitySection repaymentCapacityAssessment;

    // 6. Đánh giá rủi ro tài chính
    private FinancialRiskSection financialRiskAssessment;

    // 7. Nhận xét và kết luận thẩm định
    private AppraisalConclusionSection appraisalConclusion;

    // 8. Đề xuất cấp tín dụng
    private CreditProposalSection creditProposal;

    // 9. Phần trình ký và phê duyệt
    private SignatureSection signatureBlock;

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class GeneralCompanySection {
        private String companyName;
        private String taxCode;
        private String industryGroupName;
        private String businessDetail;
        private String companyTypeDisplay;
        private String legalRepresentative;
        private String establishedDateDisplay;
        private String address;
        private String contactInfo;
        private String analyzedPeriodsSummary;
        private String accountingStandard;
        private String currencyUnit;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class CreditRequestSection {
        private String loanPurpose;
        private BigDecimal requestedAmount;
        private String requestedAmountDisplay;
        private Integer loanTermMonths;
        private String loanTermDisplay;
        private String borrowingMethod;
        private String repaymentMethod;
        private String collateralInfo;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class FinancialConditionSection {
        private boolean multiStatementMode;
        private List<String> periodColumns; // VD: ["2023", "2024"] hoặc ["Đầu kỳ", "Cuối kỳ"]
        private List<StatementLineAnalysis> balanceSheetItems;
        private List<StatementLineAnalysis> incomeStatementItems;
        private List<StatementLineAnalysis> cashFlowStatementItems;
        private StructureChartData capitalAndAssetChart;
        private List<String> assetAndCapitalObservations;
        private List<String> revenueAndProfitObservations;
        private List<String> cashFlowAndTrendObservations;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class StatementLineAnalysis {
        private String code;
        private String key;
        private String label;
        private Map<String, BigDecimal> periodValues;
        private BigDecimal baseValue;
        private BigDecimal latestValue;
        private BigDecimal absoluteChange;
        private BigDecimal percentageChange;
        private BigDecimal structureProportionPercent; // Tỷ trọng % trên Tổng TS hoặc Doanh thu thuần
        private String fluctuationText;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class StructureChartData {
        private BigDecimal totalAssets;
        private BigDecimal currentAssets;
        private BigDecimal nonCurrentAssets;
        private BigDecimal totalLiabilities;
        private BigDecimal currentLiabilities;
        private BigDecimal equity;
        private BigDecimal netRevenue;
        private BigDecimal grossProfit;
        private BigDecimal netProfit;
        private BigDecimal debtPercent;
        private BigDecimal equityPercent;
        private BigDecimal currentAssetsPercent;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class RatioGroupSection {
        private String groupCode;
        private String groupName;
        private List<RatioAnalysisRow> ratios;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class RatioAnalysisRow {
        private String ratioCode;
        private String ratioName;
        private String formulaDisplay;
        private BigDecimal calculatedValue;
        private BigDecimal normalizedValue;
        private String formattedValue;
        private String unitDisplay;
        private BigDecimal safeThreshold;
        private BigDecimal warningThreshold;
        private BigDecimal industryBenchmark;
        private String direction;
        private Boolean isKeyRatio;
        private String bandStatus; // SAFE | WARNING | DANGER | INSUFFICIENT_DATA
        private String bandLabel;
        private String commentary;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class RepaymentCapacitySection {
        private BigDecimal operatingCashFlow;
        private String operatingCashFlowDisplay;
        private BigDecimal netProfitAfterTax;
        private String netProfitDisplay;
        private BigDecimal cashAndEquivalents;
        private BigDecimal currentLiabilities;
        private BigDecimal equity;
        private BigDecimal ocfToCurrentLiabilities;
        private BigDecimal requestedLoanToEquityPercent;
        private BigDecimal requestedLoanToAssetsPercent;
        private String cashFlowGenerationComment;
        private String shortTermObligationComment;
        private String debtServiceCoverageComment;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class FinancialRiskSection {
        private String overallRiskLevel; // THẤP | TRUNG BÌNH | CAO
        private int totalIdentifiedRisks;
        private int highOrCriticalCount;
        private int mediumCount;
        private int lowCount;
        private int accountingValidationPassed;
        private int accountingValidationTotal;
        private List<RiskItemRow> riskItems;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class RiskItemRow {
        private String riskAspect;
        private String title;
        private String severityCode;
        private String severityLabel;
        private String basisAndEvidence;
        private String controlMeasure;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class AppraisalConclusionSection {
        private BigDecimal overallHealthScore;
        private String healthClassificationDisplay;
        private String executiveSummary;
        private List<String> strengths;
        private List<String> limitationsAndWeaknesses;
        private List<String> earlyWarningSignals;
        private List<String> creditConsiderations;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class CreditProposalSection {
        private List<String> systemRecommendations;
        private String analystCommentary;
        private List<String> suggestedControlConditions;
        private String decisionSupportDisclaimer;
    }

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class SignatureSection {
        private String reportDateDisplay;
        private String preparedByTitle;
        private String preparedByName;
        private String reviewerTitle;
        private String approverTitle;
    }
}
