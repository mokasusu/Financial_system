package com.financial.modules.industry.dto;

import com.financial.modules.financialindicator.enums.EvaluationDirection;
import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;
import java.util.List;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@Schema(description = "Yêu cầu cập nhật hàng loạt thông số ngưỡng 14 chỉ số tài chính của một nhóm ngành")
public class IndustryThresholdBulkUpdateRequest {

    @NotEmpty(message = "Danh sách ngưỡng cập nhật không được rỗng")
    @Valid
    @Schema(description = "Danh sách các thông số ngưỡng cần cập nhật")
    private List<ThresholdItemUpdate> thresholds;

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class ThresholdItemUpdate {

        @NotBlank(message = "Mã chỉ số (ratioCode) không được để trống")
        @Schema(description = "Mã chỉ số tài chính", example = "CURRENT_RATIO")
        private String ratioCode;

        @NotNull(message = "Mốc an toàn (safeThreshold) không được để trống")
        @Schema(description = "Mốc An toàn (Xanh)", example = "1.5")
        private BigDecimal safeThreshold;

        @NotNull(message = "Mốc lưu ý (warningThreshold) không được để trống")
        @Schema(description = "Mốc Lưu ý (Vàng)", example = "1.0")
        private BigDecimal warningThreshold;

        @NotNull(message = "Ngưỡng trung bình ngành (industryBenchmark) không được để trống")
        @Schema(description = "Ngưỡng trung bình ngành (Benchmark)", example = "1.5")
        private BigDecimal industryBenchmark;

        @Schema(description = "Chiều đánh giá (HIGHER_IS_BETTER / LOWER_IS_BETTER)", example = "HIGHER_IS_BETTER")
        private EvaluationDirection direction;

        @Schema(description = "Hiển thị trên biểu đồ 8 tỷ số trọng yếu", example = "true")
        private Boolean isKeyRatio;
    }
}
