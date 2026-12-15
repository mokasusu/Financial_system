package com.financial.modules.industry.controller;

import com.financial.common.config.OpenApiConfig;
import com.financial.common.response.ApiResponse;
import com.financial.modules.industry.dto.*;
import com.financial.modules.industry.service.IndustryService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/industry-groups")
@RequiredArgsConstructor
@Tag(
        name = "07B. Nhóm ngành & Ngưỡng ngành Tài chính",
        description = "Quản lý danh mục nhóm ngành kinh doanh và cấu hình bộ ngưỡng 14 chỉ số tài chính (An toàn / Lưu ý / Trung bình ngành)"
)
@SecurityRequirement(name = OpenApiConfig.SECURITY_SCHEME_NAME)
public class IndustryController {

    private final IndustryService industryService;

    @GetMapping
    @Operation(
            summary = "Lấy danh sách nhóm ngành kinh doanh",
            description = "Trả về toàn bộ các nhóm ngành kinh doanh phục vụ phân loại hồ sơ vay vốn và đối chiếu ngưỡng tài chính."
    )
    public ResponseEntity<ApiResponse<List<IndustryGroupResponse>>> getAllGroups(
            @Parameter(description = "Chỉ lấy các nhóm ngành đang kích hoạt", example = "true")
            @RequestParam(required = false, defaultValue = "false") boolean activeOnly
    ) {
        return ResponseEntity.ok(ApiResponse.success(
                "Lấy danh sách nhóm ngành thành công",
                industryService.getAllGroups(activeOnly)
        ));
    }

    @GetMapping("/{id}")
    @Operation(summary = "Xem chi tiết nhóm ngành kinh doanh")
    public ResponseEntity<ApiResponse<IndustryGroupResponse>> getGroupById(@PathVariable Long id) {
        return ResponseEntity.ok(ApiResponse.success(industryService.getGroupById(id)));
    }

    @PostMapping
    @PreAuthorize("hasRole('ADMIN')")
    @ResponseStatus(HttpStatus.CREATED)
    @Operation(
            summary = "Tạo mới nhóm ngành kinh doanh",
            description = "Tạo nhóm ngành mới và tự động sao chép bộ ngưỡng 14 chỉ số khởi tạo từ nhóm ngành cơ sở."
    )
    public ResponseEntity<ApiResponse<IndustryGroupResponse>> createGroup(
            @Valid @RequestBody IndustryGroupRequest request
    ) {
        IndustryGroupResponse created = industryService.createGroup(request);
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(ApiResponse.success("Khởi tạo nhóm ngành kinh doanh thành công", created));
    }

    @PutMapping("/{id}")
    @PreAuthorize("hasRole('ADMIN')")
    @Operation(summary = "Cập nhật thông tin nhóm ngành kinh doanh")
    public ResponseEntity<ApiResponse<IndustryGroupResponse>> updateGroup(
            @PathVariable Long id,
            @Valid @RequestBody IndustryGroupUpdateRequest request
    ) {
        return ResponseEntity.ok(ApiResponse.success(
                "Cập nhật nhóm ngành thành công",
                industryService.updateGroup(id, request)
        ));
    }

    @GetMapping("/{id}/thresholds")
    @Operation(
            summary = "Lấy bộ ngưỡng 14 chỉ số tài chính của nhóm ngành",
            description = "Trả về các mốc An toàn (Xanh), Lưu ý (Vàng) và Trung bình ngành (Benchmark) cho đủ 14 tỷ số tài chính."
    )
    public ResponseEntity<ApiResponse<List<IndustryThresholdResponse>>> getThresholds(
            @PathVariable Long id
    ) {
        return ResponseEntity.ok(ApiResponse.success(
                "Lấy bộ ngưỡng ngành thành công",
                industryService.getThresholdsByGroupId(id)
        ));
    }

    @PutMapping("/{id}/thresholds")
    @PreAuthorize("hasRole('ADMIN')")
    @Operation(
            summary = "Cập nhật hàng loạt ngưỡng chỉ số của nhóm ngành",
            description = "Cho phép điều chỉnh các mốc Xanh, Vàng, Trung bình ngành và cờ hiển thị 8 tỷ số trọng yếu của nhóm ngành."
    )
    public ResponseEntity<ApiResponse<List<IndustryThresholdResponse>>> bulkUpdateThresholds(
            @PathVariable Long id,
            @Valid @RequestBody IndustryThresholdBulkUpdateRequest request
    ) {
        return ResponseEntity.ok(ApiResponse.success(
                "Đã lưu cấu hình ngưỡng ngành thành công",
                industryService.bulkUpdateThresholds(id, request)
        ));
    }

    @PostMapping("/{id}/thresholds/reset")
    @PreAuthorize("hasRole('ADMIN')")
    @Operation(
            summary = "Khôi phục bộ ngưỡng mặc định chuẩn của nhóm ngành",
            description = "Đặt lại toàn bộ 14 chỉ số của nhóm ngành về thông số chuẩn ban đầu của hệ thống."
    )
    public ResponseEntity<ApiResponse<List<IndustryThresholdResponse>>> resetThresholds(
            @PathVariable Long id
    ) {
        return ResponseEntity.ok(ApiResponse.success(
                "Đã khôi phục bộ ngưỡng chuẩn của nhóm ngành",
                industryService.resetThresholdsToPreset(id)
        ));
    }
}
