package com.financial.modules.industry.dto;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.LocalDateTime;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@Schema(description = "Thông tin nhóm ngành kinh doanh")
public class IndustryGroupResponse {

    @Schema(description = "ID nhóm ngành", example = "1")
    private Long id;

    @Schema(description = "Mã nhóm ngành", example = "MANUFACTURING")
    private String groupCode;

    @Schema(description = "Tên nhóm ngành", example = "Sản xuất công nghiệp & Chế biến")
    private String groupName;

    @Schema(description = "Mô tả đặc thù nhóm ngành")
    private String description;

    @Schema(description = "Là nhóm ngành chuẩn mặc định của hệ thống", example = "true")
    private Boolean isSystemDefault;

    @Schema(description = "Trạng thái hoạt động", example = "true")
    private Boolean isActive;

    @Schema(description = "Số lượng ngưỡng chỉ số tài chính được cấu hình", example = "14")
    private Long thresholdCount;

    private LocalDateTime createdAt;
    private LocalDateTime updatedAt;
}
