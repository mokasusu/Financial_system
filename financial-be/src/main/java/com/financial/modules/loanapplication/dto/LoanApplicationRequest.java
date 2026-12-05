package com.financial.modules.loanapplication.dto;

import com.financial.modules.company.enums.CompanyType;
import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;
import java.time.LocalDate;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@Schema(description = "Yêu cầu khởi tạo hoặc cập nhật Hồ sơ Yêu cầu Vay vốn")
public class LoanApplicationRequest {

    @NotBlank(message = "Tên doanh nghiệp không được để trống")
    @Size(max = 255, message = "Tên doanh nghiệp tối đa 255 ký tự")
    @Schema(description = "Tên đầy đủ của doanh nghiệp đề nghị cấp tín dụng", example = "Công ty Cổ phần Sản xuất Thép Hòa Bình")
    private String companyName;

    @Size(max = 30, message = "Mã số thuế tối đa 30 ký tự")
    @Schema(description = "Mã số thuế doanh nghiệp (nếu có)", example = "0101234567")
    private String taxCode;

    @NotNull(message = "Nhóm ngành kinh doanh không được để trống")
    @Schema(description = "ID nhóm ngành kinh doanh phục vụ áp dụng bộ ngưỡng tài chính", example = "2")
    private Long industryGroupId;

    @Schema(description = "Loại hình pháp lý doanh nghiệp", example = "JOINT_STOCK_COMPANY")
    private CompanyType companyType;

    @Size(max = 500, message = "Chi tiết ngành nghề tối đa 500 ký tự")
    @Schema(description = "Chi tiết lĩnh vực sản xuất kinh doanh chính", example = "Sản xuất cấu kiện kim loại và thép xây dựng")
    private String businessDetail;

    @Schema(description = "Ngày thành lập doanh nghiệp", example = "2018-05-15")
    private LocalDate establishedDate;

    @Size(max = 255)
    @Schema(description = "Người đại diện theo pháp luật", example = "Nguyễn Văn An")
    private String legalRepresentative;

    @Size(max = 500)
    @Schema(description = "Địa chỉ trụ sở chính", example = "KCN Bắc Thăng Long, Đông Anh, Hà Nội")
    private String address;

    @Size(max = 30)
    @Schema(description = "Số điện thoại liên hệ", example = "02438889999")
    private String phone;

    @Size(max = 150)
    @Schema(description = "Email doanh nghiệp", example = "contact@thephoabinh.vn")
    private String email;

    @Size(max = 255)
    @Schema(description = "Website doanh nghiệp", example = "https://thephoabinh.vn")
    private String website;

    // --- Thông tin đề nghị cấp tín dụng ---
    @Schema(description = "Mục đích vay vốn", example = "Bổ sung vốn lưu động phục vụ mua nguyên vật liệu quý III-IV/2026")
    private String loanPurpose;

    @DecimalMin(value = "0.0", inclusive = false, message = "Số tiền đề nghị vay phải lớn hơn 0")
    @Schema(description = "Số tiền đề nghị vay (VNĐ)", example = "15000000000")
    private BigDecimal requestedAmount;

    @Min(value = 1, message = "Thời hạn vay tối thiểu 1 tháng")
    @Schema(description = "Thời hạn vay đề nghị (tháng)", example = "12")
    private Integer loanTermMonths;

    @Size(max = 255)
    @Schema(description = "Phương thức vay vốn", example = "Cho vay theo hạn mức tín dụng")
    private String borrowingMethod;

    @Size(max = 255)
    @Schema(description = "Phương thức trả nợ gốc và lãi", example = "Trả lãi hàng tháng, gốc trả cuối kỳ theo từng khế ước nhận nợ")
    private String repaymentMethod;

    @Schema(description = "Thông tin tài sản bảo đảm dự kiến", example = "Thế chấp nhà xưởng và dây chuyền máy móc tại KCN Bắc Thăng Long")
    private String collateralInfo;

    @Schema(description = "Nhận xét / Kiến nghị bổ sung của chuyên viên thẩm định cho tờ trình")
    private String analystNotes;
}
