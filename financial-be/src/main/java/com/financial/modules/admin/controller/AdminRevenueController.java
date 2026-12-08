package com.financial.modules.admin.controller;

import com.financial.common.response.ApiResponse;
import com.financial.common.response.PageResponse;
import com.financial.modules.admin.dto.AdminOrderResponse;
import com.financial.modules.admin.dto.AdminRevenueSummaryResponse;
import com.financial.modules.admin.service.AdminRevenueService;
import com.financial.modules.billing.enums.PaymentOrderStatus;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.data.domain.PageRequest;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.nio.charset.StandardCharsets;
import java.time.LocalDate;

@RestController
@RequestMapping("/api/admin/revenue")
@PreAuthorize("hasRole('ADMIN')")
@Tag(name = "12. Admin - Revenue & Analytics", description = "Revenue summary, order history and CSV export")
public class AdminRevenueController {

    private static final int MAX_PAGE_SIZE = 100;

    private final AdminRevenueService service;

    public AdminRevenueController(AdminRevenueService service) {
        this.service = service;
    }

    @GetMapping("/summary")
    @Operation(summary = "Revenue dashboard summary (filterable by ALL/MOCK/REAL and date range)")
    public ResponseEntity<ApiResponse<AdminRevenueSummaryResponse>> summary(
            @RequestParam(required = false, defaultValue = "ALL") String mockFilter,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate from,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate to) {
        return ResponseEntity.ok(ApiResponse.success(service.getSummary(mockFilter, from, to)));
    }

    @GetMapping("/orders")
    @Operation(summary = "Paginated payment orders across all users")
    public ResponseEntity<ApiResponse<PageResponse<AdminOrderResponse>>> orders(
            @RequestParam(required = false) PaymentOrderStatus status,
            @RequestParam(required = false, defaultValue = "ALL") String mockFilter,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        PageRequest pageable = PageRequest.of(Math.max(0, page), Math.min(Math.max(1, size), MAX_PAGE_SIZE));
        return ResponseEntity.ok(ApiResponse.success(PageResponse.from(service.listOrders(status, mockFilter, pageable))));
    }

    @GetMapping(value = "/orders/export", produces = "text/csv; charset=UTF-8")
    @Operation(summary = "Export filtered orders as CSV")
    public ResponseEntity<byte[]> exportCsv(
            @RequestParam(required = false) PaymentOrderStatus status,
            @RequestParam(required = false, defaultValue = "ALL") String mockFilter) {
        String csv = service.exportOrdersCsv(status, mockFilter);
        return ResponseEntity.ok()
                .contentType(new MediaType("text", "csv", StandardCharsets.UTF_8))
                .header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=\"revenue-orders.csv\"")
                .body(csv.getBytes(StandardCharsets.UTF_8));
    }
}