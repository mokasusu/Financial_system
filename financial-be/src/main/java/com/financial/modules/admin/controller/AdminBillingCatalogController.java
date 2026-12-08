package com.financial.modules.admin.controller;

import com.financial.common.response.ApiResponse;
import com.financial.modules.admin.dto.AdminCreditPackResponse;
import com.financial.modules.admin.dto.AdminPlanResponse;
import com.financial.modules.admin.dto.CreditPackUpsertRequest;
import com.financial.modules.admin.dto.PlanUpsertRequest;
import com.financial.modules.admin.service.AdminPlanService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/admin")
@PreAuthorize("hasRole('ADMIN')")
@Tag(name = "10. Admin - Plans & Credit Packs", description = "Manage pricing: plans (price, cycle, quotas) and loose credit packs")
public class AdminBillingCatalogController {

    private final AdminPlanService service;

    public AdminBillingCatalogController(AdminPlanService service) {
        this.service = service;
    }

    @GetMapping("/plans")
    @Operation(summary = "List all plans including inactive ones")
    public ResponseEntity<ApiResponse<List<AdminPlanResponse>>> listPlans() {
        return ResponseEntity.ok(ApiResponse.success(service.listPlans()));
    }

    @PostMapping("/plans")
    @Operation(summary = "Create a plan")
    public ResponseEntity<ApiResponse<AdminPlanResponse>> createPlan(@Valid @RequestBody PlanUpsertRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(ApiResponse.success("Đã tạo gói cước", service.createPlan(request)));
    }

    @PutMapping("/plans/{id}")
    @Operation(summary = "Update a plan (does not affect running subscriptions)")
    public ResponseEntity<ApiResponse<AdminPlanResponse>> updatePlan(
            @PathVariable Long id, @Valid @RequestBody PlanUpsertRequest request) {
        return ResponseEntity.ok(ApiResponse.success("Đã cập nhật gói cước", service.updatePlan(id, request)));
    }

    @PatchMapping("/plans/{id}/active")
    @Operation(summary = "Show/hide a plan for sale")
    public ResponseEntity<ApiResponse<AdminPlanResponse>> setPlanActive(
            @PathVariable Long id, @RequestParam boolean active) {
        return ResponseEntity.ok(ApiResponse.success(service.setPlanActive(id, active)));
    }

    @GetMapping("/credit-packs")
    @Operation(summary = "List all credit packs including inactive ones")
    public ResponseEntity<ApiResponse<List<AdminCreditPackResponse>>> listPacks() {
        return ResponseEntity.ok(ApiResponse.success(service.listPacks()));
    }

    @PostMapping("/credit-packs")
    @Operation(summary = "Create a credit pack")
    public ResponseEntity<ApiResponse<AdminCreditPackResponse>> createPack(
            @Valid @RequestBody CreditPackUpsertRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(ApiResponse.success("Đã tạo gói lượt", service.createPack(request)));
    }

    @PutMapping("/credit-packs/{id}")
    @Operation(summary = "Update a credit pack")
    public ResponseEntity<ApiResponse<AdminCreditPackResponse>> updatePack(
            @PathVariable Long id, @Valid @RequestBody CreditPackUpsertRequest request) {
        return ResponseEntity.ok(ApiResponse.success("Đã cập nhật gói lượt", service.updatePack(id, request)));
    }

    @PatchMapping("/credit-packs/{id}/active")
    @Operation(summary = "Show/hide a credit pack for sale")
    public ResponseEntity<ApiResponse<AdminCreditPackResponse>> setPackActive(
            @PathVariable Long id, @RequestParam boolean active) {
        return ResponseEntity.ok(ApiResponse.success(service.setPackActive(id, active)));
    }
}