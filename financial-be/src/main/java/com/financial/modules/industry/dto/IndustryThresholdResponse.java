package com.financial.modules.industry.dto;

import com.financial.modules.financialindicator.enums.EvaluationDirection;
import com.financial.modules.financialindicator.enums.FinancialRatioCategory;
import com.financial.modules.financialindicator.enums.FinancialUnit;
import io.swagger.v3.oas.annotations.media.Schema;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@Schema(description = "Thông số ngưỡng đánh giá của 1 chỉ số tài chính theo nhóm ngành")
public class IndustryThresholdResponse {

    @Schema(description = "ID cấu hình ngưỡng", example = "10")
    private Long id;

    @Schema(description = "ID nhóm ngành", example = "1")
    private Long industryGroupId;

    @Schema(description = "Mã nhóm ngành", example = "MANUFACTURING")
    private String industryGroupCode;

    @Schema(description = "Tên nhóm ngành", example = "Sản xuất công nghiệp & Chế biến")
    private String industryGroupName;

    @Schema(description = "Mã chỉ số tài chính", example = "CURRENT_RATIO")
    private String ratioCode;

    @Schema(description = "Tên chỉ số tài chính", example = "Chỉ số thanh toán hiện hành")
    private String ratioName;

    @Schema(description = "Nhóm phân loại chỉ số", example = "LIQUIDITY")
    private FinancialRatioCategory category;

    @Schema(description = "Công thức tính toán chuẩn", example = "CURRENT_ASSETS / CURRENT_LIABILITIES")
    private String formulaExpression;

    @Schema(description = "Chiều đánh giá tốt/xấu", example = "HIGHER_IS_BETTER")
    private EvaluationDirection direction;

    @Schema(description = "Mốc An toàn (Xanh)", example = "1.5000")
    private BigDecimal safeThreshold;

    @Schema(description = "Mốc Lưu ý (Vàng)", example = "1.1000")
    private BigDecimal warningThreshold;

    @Schema(description = "Ngưỡng trung bình ngành (Benchmark)", example = "1.5000")
    private BigDecimal industryBenchmark;

    @Schema(description = "Đơn vị tính", example = "TIMES")
    private FinancialUnit unit;

    @Schema(description = "Thuộc 4 KPI cốt lõi trên Dashboard", example = "true")
    private Boolean isCoreKpi;

    @Schema(description = "Thuộc 8 tỷ số trọng yếu so sánh ngưỡng ngành", example = "true")
    private Boolean isKeyRatio;

    @Schema(description = "Mô tả ý nghĩa chỉ số")
    private String description;

    private LocalDateTime updatedAt;
}
