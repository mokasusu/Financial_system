package com.financial.modules.dashboard.dto;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@Schema(description = "Current financial amounts for one confirmed reporting period")
public class DashboardFinancialGrowthPointDTO {

    @Schema(description = "Stable key for the reporting period", example = "FY2024")
    private String periodKey;

    @Schema(description = "Display label for the reporting period", example = "FY2024")
    private String periodLabel;

    @Schema(description = "Period granularity: annual or quarter", example = "annual")
    private String periodKind;

    @Schema(description = "Net revenue current value in the report", example = "125000000000")
    private BigDecimal netRevenue;

    @Schema(description = "Net profit after tax current value in the report", example = "25000000000")
    private BigDecimal netProfit;

    @Schema(description = "Total assets current value in the report", example = "1000000000000")
    private BigDecimal totalAssets;

    @Schema(description = "Total liabilities current value in the report", example = "400000000000")
    private BigDecimal totalLiabilities;
}
