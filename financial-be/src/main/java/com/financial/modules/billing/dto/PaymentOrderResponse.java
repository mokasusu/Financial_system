package com.financial.modules.billing.dto;

import com.financial.modules.billing.entity.PaymentOrder;
import com.financial.modules.billing.enums.OrderItemType;
import com.financial.modules.billing.enums.PaymentOrderStatus;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public record PaymentOrderResponse(
        Long id,
        OrderItemType itemType,
        Long itemId,
        String itemCode,
        String itemName,
        BigDecimal amount,
        PaymentOrderStatus status,
        String txnRef,
        String provider,
        String providerTxnNo,
        boolean mock,
        String qrPayload,
        String qrImageUrl,
        String bankCode,
        String bankAccountNo,
        String bankAccountName,
        LocalDateTime expiresAt,
        LocalDateTime paidAt,
        LocalDateTime createdAt) {

    public static PaymentOrderResponse from(PaymentOrder o) {
        return new PaymentOrderResponse(
                o.getId(), o.getItemType(), o.getItemId(), o.getItemCode(), o.getItemName(),
                o.getAmount(), o.getStatus(), o.getTxnRef(), o.getProvider(), o.getProviderTxnNo(),
                Boolean.TRUE.equals(o.getMock()), o.getQrPayload(), o.getQrImageUrl(),
                o.getBankCode(), o.getBankAccountNo(), o.getBankAccountName(),
                o.getExpiresAt(), o.getPaidAt(), o.getCreatedAt());
    }
}