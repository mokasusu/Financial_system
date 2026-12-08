package com.financial.modules.billing.controller;

import com.financial.common.response.ApiResponse;
import com.financial.common.response.PageResponse;
import com.financial.modules.auth.security.UserPrincipal;
import com.financial.modules.billing.dto.BillingSummaryResponse;
import com.financial.modules.billing.dto.CreateOrderRequest;
import com.financial.modules.billing.dto.MockPayRequest;
import com.financial.modules.billing.dto.PaymentOrderResponse;
import com.financial.modules.billing.dto.PricingCatalogResponse;
import com.financial.modules.billing.dto.UserUsageLogResponse;
import com.financial.modules.billing.repository.UsageLogRepository;
import com.financial.modules.billing.service.BillingService;
import com.financial.modules.billing.service.PaymentService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/billing")
@Tag(name = "9. Billing", description = "Plans, credit packs, payment orders and remaining usage")
public class BillingController {

    private static final int MAX_PAGE_SIZE = 100;

    private final BillingService billingService;
    private final PaymentService paymentService;
    private final UsageLogRepository usageLogRepository;

    public BillingController(
            BillingService billingService,
            PaymentService paymentService,
            UsageLogRepository usageLogRepository) {
        this.billingService = billingService;
        this.paymentService = paymentService;
        this.usageLogRepository = usageLogRepository;
    }

    @GetMapping("/me")
    @Operation(summary = "Current plan and remaining OCR/AI/export credits")
    public ResponseEntity<ApiResponse<BillingSummaryResponse>> getMySummary(
            @AuthenticationPrincipal UserPrincipal userPrincipal) {
        return ResponseEntity.ok(ApiResponse.success(billingService.getSummary(userPrincipal.getId())));
    }

    @GetMapping("/plans")
    @Operation(summary = "Active plans and credit packs available for purchase")
    public ResponseEntity<ApiResponse<PricingCatalogResponse>> getCatalog() {
        return ResponseEntity.ok(ApiResponse.success(billingService.getCatalog()));
    }

    @PostMapping("/orders")
    @Operation(summary = "Create a payment order and generate a VNPay/VietQR code")
    public ResponseEntity<ApiResponse<PaymentOrderResponse>> createOrder(
            @AuthenticationPrincipal UserPrincipal userPrincipal,
            @Valid @RequestBody CreateOrderRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(ApiResponse.success("Đã tạo đơn thanh toán",
                        paymentService.createOrder(userPrincipal.getId(), request)));
    }

    @GetMapping("/orders/{id}")
    @Operation(summary = "Get a payment order's status (used for checkout polling)")
    public ResponseEntity<ApiResponse<PaymentOrderResponse>> getOrder(
            @AuthenticationPrincipal UserPrincipal userPrincipal,
            @PathVariable Long id) {
        return ResponseEntity.ok(ApiResponse.success(paymentService.getOrder(userPrincipal.getId(), id)));
    }

    @GetMapping("/orders")
    @Operation(summary = "List the current user's payment orders")
    public ResponseEntity<ApiResponse<PageResponse<PaymentOrderResponse>>> listOrders(
            @AuthenticationPrincipal UserPrincipal userPrincipal,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        PageRequest pageable = PageRequest.of(Math.max(0, page), Math.min(Math.max(1, size), MAX_PAGE_SIZE));
        return ResponseEntity.ok(ApiResponse.success(
                PageResponse.from(paymentService.listOrders(userPrincipal.getId(), pageable))));
    }

    @PostMapping("/orders/{id}/mock-pay")
    @Operation(summary = "Simulate VNPay IPN callback for an order (when app.payment.mock=true)")
    public ResponseEntity<ApiResponse<PaymentOrderResponse>> mockPay(
            @AuthenticationPrincipal UserPrincipal userPrincipal,
            @PathVariable Long id,
            @RequestBody(required = false) MockPayRequest request) {
        boolean success = request == null || request.isSuccess();
        PaymentOrderResponse res = paymentService.mockPay(userPrincipal.getId(), id, success);
        String msg = success ? "Thanh toán thành công" : "Đã ghi nhận giao dịch thất bại";
        return ResponseEntity.ok(ApiResponse.success(msg, res));
    }

    @GetMapping("/usage")
    @Operation(summary = "List the current user's credit usage history")
    public ResponseEntity<ApiResponse<PageResponse<UserUsageLogResponse>>> listUsage(
            @AuthenticationPrincipal UserPrincipal userPrincipal,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        PageRequest pageable = PageRequest.of(Math.max(0, page), Math.min(Math.max(1, size), MAX_PAGE_SIZE));
        Page<UserUsageLogResponse> logs = usageLogRepository
                .findByUserIdOrderByIdDesc(userPrincipal.getId(), pageable)
                .map(UserUsageLogResponse::from);
        return ResponseEntity.ok(ApiResponse.success(PageResponse.from(logs)));
    }
}