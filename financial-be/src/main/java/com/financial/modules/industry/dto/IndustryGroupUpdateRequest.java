package com.financial.modules.industry.dto;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@Schema(description = "Yêu cầu cập nhật thông tin nhóm ngành kinh doanh")
public class IndustryGroupUpdateRequest {

    @NotBlank(message = "Tên nhóm ngành không được để trống")
    @Size(max = 255, message = "Tên nhóm ngành tối đa 255 ký tự")
    @Schema(description = "Tên nhóm ngành kinh doanh", example = "Sản xuất công nghiệp & Chế biến")
    private String groupName;

    @Size(max = 500, message = "Mô tả tối đa 500 ký tự")
    @Schema(description = "Mô tả đặc thù nhóm ngành", example = "Tài sản cố định và tồn kho lớn")
    private String description;

    @Schema(description = "Trạng thái kích hoạt nhóm ngành", example = "true")
    private Boolean isActive;
}
