package com.financial.modules.admin.controller;

import com.financial.common.response.ApiResponse;
import com.financial.common.response.PageResponse;
import com.financial.modules.admin.dto.AdjustCreditsRequest;
import com.financial.modules.admin.dto.AdminUserDetailResponse;
import com.financial.modules.admin.dto.AdminUserResponse;
import com.financial.modules.admin.dto.AssignPlanRequest;
import com.financial.modules.admin.dto.UserRoleUpdateRequest;
import com.financial.modules.admin.entity.AdminAuditLog;
import com.financial.modules.admin.repository.AdminAuditLogRepository;
import com.financial.modules.admin.service.AdminUserService;
import com.financial.modules.auth.security.UserPrincipal;
import com.financial.modules.user.dto.UserStatusUpdateRequest;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/admin")
@PreAuthorize("hasRole('ADMIN')")
@Tag(name = "11. Admin - Users & Access", description = "Manage users: role, lock/unlock, plan assignment and credit adjustments")
public class AdminUserController {

    private static final int MAX_PAGE_SIZE = 100;

    private final AdminUserService service;
    private final AdminAuditLogRepository auditRepository;

    public AdminUserController(AdminUserService service, AdminAuditLogRepository auditRepository) {
        this.service = service;
        this.auditRepository = auditRepository;
    }

    @GetMapping("/users")
    @Operation(summary = "Search users with their plan and remaining credits")
    public ResponseEntity<ApiResponse<PageResponse<AdminUserResponse>>> list(
            @RequestParam(required = false, defaultValue = "") String q,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        PageRequest pageable = PageRequest.of(Math.max(0, page), Math.min(Math.max(1, size), MAX_PAGE_SIZE),
                Sort.by(Sort.Direction.DESC, "createdAt"));
        return ResponseEntity.ok(ApiResponse.success(PageResponse.from(service.list(q, pageable))));
    }

    @GetMapping("/users/{id}")
    @Operation(summary = "User detail with recent credit usage")
    public ResponseEntity<ApiResponse<AdminUserDetailResponse>> detail(@PathVariable Long id) {
        return ResponseEntity.ok(ApiResponse.success(service.detail(id)));
    }

    @PatchMapping("/users/{id}/role")
    @Operation(summary = "Change a user's role")
    public ResponseEntity<ApiResponse<AdminUserResponse>> updateRole(
            @AuthenticationPrincipal UserPrincipal admin,
            @PathVariable Long id,
            @Valid @RequestBody UserRoleUpdateRequest request) {
        return ResponseEntity.ok(ApiResponse.success("Đã cập nhật quyền", service.updateRole(admin.getId(), id, request.role())));
    }

    @PatchMapping("/users/{id}/status")
    @Operation(summary = "Lock / unlock a user account")
    public ResponseEntity<ApiResponse<AdminUserResponse>> updateStatus(
            @AuthenticationPrincipal UserPrincipal admin,
            @PathVariable Long id,
            @Valid @RequestBody UserStatusUpdateRequest request) {
        return ResponseEntity.ok(ApiResponse.success("Đã cập nhật trạng thái", service.updateStatus(admin.getId(), id, request.getStatus())));
    }

    @PostMapping("/users/{id}/subscription")
    @Operation(summary = "Assign a plan to a user (replaces the current subscription)")
    public ResponseEntity<ApiResponse<AdminUserResponse>> assignPlan(
            @PathVariable Long id, @Valid @RequestBody AssignPlanRequest request) {
        return ResponseEntity.ok(ApiResponse.success("Đã gán gói cước", service.assignPlan(id, request.planId())));
    }

    @DeleteMapping("/users/{id}/subscription")
    @Operation(summary = "Cancel a user's active subscription")
    public ResponseEntity<ApiResponse<AdminUserResponse>> cancelSubscription(@PathVariable Long id) {
        return ResponseEntity.ok(ApiResponse.success("Đã hủy gói cước", service.cancelSubscription(id)));
    }

    @PostMapping("/users/{id}/credits")
    @Operation(summary = "Add or remove loose credits (audited)")
    public ResponseEntity<ApiResponse<AdminUserResponse>> adjustCredits(
            @PathVariable Long id, @Valid @RequestBody AdjustCreditsRequest request) {
        return ResponseEntity.ok(ApiResponse.success("Đã điều chỉnh lượt", service.adjustCredits(id, request)));
    }

    @GetMapping("/audit-logs")
    @Operation(summary = "Recent administrative actions")
    public ResponseEntity<ApiResponse<PageResponse<AdminAuditLog>>> auditLogs(
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "50") int size) {
        PageRequest pageable = PageRequest.of(Math.max(0, page), Math.min(Math.max(1, size), MAX_PAGE_SIZE));
        return ResponseEntity.ok(ApiResponse.success(PageResponse.from(auditRepository.findAllByOrderByIdDesc(pageable))));
    }
}