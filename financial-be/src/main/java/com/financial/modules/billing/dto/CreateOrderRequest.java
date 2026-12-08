package com.financial.modules.billing.dto;

import com.financial.modules.billing.enums.OrderItemType;
import jakarta.validation.constraints.NotNull;

public record CreateOrderRequest(
        @NotNull OrderItemType itemType,
        @NotNull Long itemId) {
}