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
@Schema(description = "Yêu cầu khởi tạo nhóm ngành kinh doanh mới")
public class IndustryGroupRequest {

    @NotBlank(message = "Mã nhóm ngành không được để trống")
    @Size(max = 60, message = "Mã nhóm ngành tối đa 60 ký tự")
    @Schema(description = "Mã nhóm ngành duy nhất (viết hoa, không dấu)", example = "FOOD_BEVERAGE")
    private String groupCode;

    @NotBlank(message = "Tên nhóm ngành không được để trống")
    @Size(max = 255, message = "Tên nhóm ngành tối đa 255 ký tự")
    @Schema(description = "Tên nhóm ngành kinh doanh bằng Tiếng Việt", example = "Thực phẩm & Đồ uống (F&B)")
    private String groupName;

    @Size(max = 500, message = "Mô tả tối đa 500 ký tự")
    @Schema(description = "Mô tả đặc thù tài chính của nhóm ngành", example = "Ngành hàng tiêu dùng thiết yếu có vòng quay tồn kho nhanh")
    private String description;

    @Schema(description = "Mã nhóm ngành cơ sở để sao chép bộ ngưỡng ban đầu (mặc định GENERAL)", example = "GENERAL")
    private String baseGroupCode;
}
