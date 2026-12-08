package com.financial.modules.admin.dto;

import com.financial.modules.billing.entity.PaymentOrder;
import com.financial.modules.billing.enums.OrderItemType;
import com.financial.modules.billing.enums.PaymentOrderStatus;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public record AdminOrderResponse(
        Long id,
        Long userId,
        String userEmail,
        String userFullName,
        String txnRef,
        OrderItemType itemType,
        String itemCode,
        String itemName,
        BigDecimal amount,
        PaymentOrderStatus status,
        String provider,
        boolean mock,
        LocalDateTime paidAt,
        LocalDateTime createdAt) {

    public static AdminOrderResponse from(PaymentOrder o, String email, String fullName) {
        return new AdminOrderResponse(
                o.getId(), o.getUserId(), email, fullName, o.getTxnRef(),
                o.getItemType(), o.getItemCode(), o.getItemName(), o.getAmount(),
                o.getStatus(), o.getProvider(), Boolean.TRUE.equals(o.getMock()),
                o.getPaidAt(), o.getCreatedAt());
    }
}