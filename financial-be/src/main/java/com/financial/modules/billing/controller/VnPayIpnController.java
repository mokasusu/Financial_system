package com.financial.modules.billing.controller;

import com.financial.modules.billing.service.PaymentService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

/**
 * Standard VNPay IPN callback endpoint (public, authenticated solely by HMAC-SHA512 vnp_SecureHash).
 */
@RestController
@RequestMapping("/api/payment/vnpay")
@Tag(name = "9. Billing", description = "VNPay IPN webhook")
public class VnPayIpnController {

    private final PaymentService paymentService;

    public VnPayIpnController(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    @GetMapping("/ipn")
    @Operation(summary = "VNPay IPN callback")
    public ResponseEntity<Map<String, String>> handleIpn(@RequestParam Map<String, String> params) {
        PaymentService.IpnResult result = paymentService.processIpn(params);
        return ResponseEntity.ok(Map.of(
                "RspCode", result.rspCode(),
                "Message", result.message()
        ));
    }
}