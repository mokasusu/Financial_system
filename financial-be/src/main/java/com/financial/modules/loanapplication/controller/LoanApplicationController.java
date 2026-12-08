package com.financial.modules.loanapplication.controller;

import com.financial.common.config.OpenApiConfig;
import com.financial.common.response.ApiResponse;
import com.financial.common.response.PageResponse;
import com.financial.modules.auth.security.UserPrincipal;
import com.financial.modules.billing.enums.UsageFeature;
import com.financial.modules.billing.service.EntitlementService;
import com.financial.modules.loanapplication.dto.CreditProposalReportResponse;
import com.financial.modules.loanapplication.dto.LoanApplicationRequest;
import com.financial.modules.loanapplication.dto.LoanApplicationResponse;
import com.financial.modules.loanapplication.dto.TaxCodeLookupResponse;
import com.financial.modules.loanapplication.enums.LoanWorkflowStatus;
import com.financial.modules.loanapplication.service.CreditProposalReportService;
import com.financial.modules.loanapplication.service.LoanApplicationService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/loan-applications")
@RequiredArgsConstructor
@Tag(
        name = "02B. Hồ sơ Yêu cầu Vay vốn & Tờ trình Tín dụng",
        description = "Quản lý đa hồ sơ yêu cầu vay vốn theo nhóm ngành, liên kết nhiều kỳ BCTC và kết xuất dữ liệu Báo cáo & Tờ trình đề xuất cấp tín dụng (9 mục chuẩn ngân hàng)"
)
@SecurityRequirement(name = OpenApiConfig.SECURITY_SCHEME_NAME)
public class LoanApplicationController {

    private final LoanApplicationService loanApplicationService;
    private final CreditProposalReportService creditProposalReportService;
    private final EntitlementService entitlementService;

    @GetMapping
    @Operation(
            summary = "Danh sách hồ sơ yêu cầu vay vốn",
            description = "Lấy danh sách phân trang các hồ sơ vay do chuyên viên tạo, hỗ trợ tìm kiếm theo Tên DN / MST / Mã hồ sơ và lọc theo nhóm ngành."
    )
    public ResponseEntity<ApiResponse<PageResponse<LoanApplicationResponse>>> getLoanApplications(
            @AuthenticationPrincipal UserPrincipal userPrincipal,
            @Parameter(description = "Từ khóa tìm kiếm (Tên DN, MST, Mã hồ sơ)")
            @RequestParam(required = false) String keyword,
            @Parameter(description = "Lọc theo ID nhóm ngành")
            @RequestParam(required = false) Long industryGroupId,
            @Parameter(description = "Lọc theo tiến độ phân tích")
            @RequestParam(required = false) LoanWorkflowStatus status,
            @PageableDefault(size = 20, sort = "updatedAt", direction = Sort.Direction.DESC) Pageable pageable
    ) {
        return ResponseEntity.ok(ApiResponse.success(
                loanApplicationService.getLoanApplications(
                        userPrincipal.getId(), keyword, industryGroupId, status, pageable
                )
        ));
    }

    @GetMapping("/lookup-tax-code")
    @Operation(
            summary = "Gợi ý điền nhanh thông tin doanh nghiệp từ MST cũ",
            description = "Tra cứu thông tin doanh nghiệp từ hồ sơ vay gần nhất có cùng Mã số thuế của chuyên viên."
    )
    public ResponseEntity<ApiResponse<TaxCodeLookupResponse>> lookupByTaxCode(
            @AuthenticationPrincipal UserPrincipal userPrincipal,
            @RequestParam String taxCode
    ) {
        return ResponseEntity.ok(ApiResponse.success(
                loanApplicationService.lookupByTaxCode(userPrincipal.getId(), taxCode)
        ));
    }

    @GetMapping("/{id}")
    @Operation(
            summary = "Xem chi tiết hồ sơ yêu cầu vay vốn",
            description = "Trả về đầy đủ thông tin doanh nghiệp, thông tin đề nghị cấp tín dụng, nhóm ngành và danh sách các kỳ BCTC thuộc hồ sơ."
    )
    public ResponseEntity<ApiResponse<LoanApplicationResponse>> getLoanApplicationById(
            @AuthenticationPrincipal UserPrincipal userPrincipal,
            @PathVariable Long id
    ) {
        return ResponseEntity.ok(ApiResponse.success(
                loanApplicationService.getLoanApplicationById(userPrincipal.getId(), id)
        ));
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    @Operation(summary = "Khởi tạo hồ sơ yêu cầu vay vốn mới")
    public ResponseEntity<ApiResponse<LoanApplicationResponse>> createLoanApplication(
            @AuthenticationPrincipal UserPrincipal userPrincipal,
            @Valid @RequestBody LoanApplicationRequest request
    ) {
        LoanApplicationResponse created = loanApplicationService.createLoanApplication(userPrincipal.getId(), request);
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(ApiResponse.success("Tạo hồ sơ yêu cầu vay vốn thành công", created));
    }

    @PutMapping("/{id}")
    @Operation(summary = "Cập nhật thông tin hồ sơ yêu cầu vay vốn")
    public ResponseEntity<ApiResponse<LoanApplicationResponse>> updateLoanApplication(
            @AuthenticationPrincipal UserPrincipal userPrincipal,
            @PathVariable Long id,
            @Valid @RequestBody LoanApplicationRequest request
    ) {
        return ResponseEntity.ok(ApiResponse.success(
                "Cập nhật hồ sơ yêu cầu vay vốn thành công",
                loanApplicationService.updateLoanApplication(userPrincipal.getId(), id, request)
        ));
    }

    @DeleteMapping("/{id}")
    @Operation(summary = "Xóa mềm hồ sơ yêu cầu vay vốn")
    public ResponseEntity<ApiResponse<Void>> deleteLoanApplication(
            @AuthenticationPrincipal UserPrincipal userPrincipal,
            @PathVariable Long id
    ) {
        loanApplicationService.deleteLoanApplication(userPrincipal.getId(), id);
        return ResponseEntity.ok(ApiResponse.success("Đã xóa hồ sơ yêu cầu vay vốn", null));
    }

    @GetMapping("/{id}/credit-proposal-report")
    @Operation(
            summary = "Tổng hợp dữ liệu Báo cáo Phân tích Tài chính & Tờ trình Đề xuất Cấp tín dụng (9 mục)",
            description = "Tính toán đầy đủ 9 mục chuẩn nghiệp vụ ngân hàng bằng BigDecimal để xuất ra 01 file PDF thống nhất. Không tự quyết định phê duyệt/từ chối vay."
    )
    public ResponseEntity<ApiResponse<CreditProposalReportResponse>> getCreditProposalReport(
            @AuthenticationPrincipal UserPrincipal userPrincipal,
            @PathVariable Long id,
            @Parameter(description = "ID phiên BCTC trọng tâm cần phân tích sâu (mặc định lấy kỳ BCTC mới nhất đã xác nhận)")
            @RequestParam(required = false) Long statementId
    ) {
        CreditProposalReportResponse report =
                creditProposalReportService.generateProposalReport(userPrincipal.getId(), id, statementId);
        // Charged once per loan application (re-opening the same proposal is free), and only after the report was built.
        entitlementService.reserve(userPrincipal.getId(), UsageFeature.EXPORT, id);
        entitlementService.commitQuietly(UsageFeature.EXPORT, id);
        return ResponseEntity.ok(ApiResponse.success(
                "Tổng hợp dữ liệu tờ trình đề xuất cấp tín dụng thành công",
                report
        ));
    }
}
