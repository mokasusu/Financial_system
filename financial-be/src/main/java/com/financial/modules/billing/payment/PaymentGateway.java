package com.financial.modules.billing.payment;

import com.financial.modules.billing.entity.PaymentOrder;

import java.util.Map;

/**
 * Abstraction over payment providers (currently MockVnPayGateway; can be swapped to real VNPay sandbox/prod).
 */
public interface PaymentGateway {

    String providerName();

    boolean isMock();

    /** Builds QR payload, QR image URL and bank transfer details for a newly created order. */
    QrCheckoutData createQrCheckout(PaymentOrder order);

    /** Builds a signed IPN parameter map for simulated payment callbacks (only when mock mode is enabled). */
    Map<String, String> buildMockIpnParams(PaymentOrder order, boolean success);

    /** Validates the gateway signature (e.g. VNPay HMAC-SHA512 vnp_SecureHash). */
    boolean verifyIpnSignature(Map<String, String> params);

    record QrCheckoutData(
            String qrPayload,
            String qrImageUrl,
            String bankCode,
            String bankAccountNo,
            String bankAccountName) {
    }
}