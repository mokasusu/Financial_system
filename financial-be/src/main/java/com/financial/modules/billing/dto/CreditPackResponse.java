package com.financial.modules.billing.dto;

import com.financial.modules.billing.entity.CreditPack;
import com.financial.modules.billing.enums.UsageFeature;

import java.math.BigDecimal;

public record CreditPackResponse(
        Long id,
        String code,
        String name,
        UsageFeature feature,
        int quantity,
        BigDecimal price) {

    public static CreditPackResponse from(CreditPack pack) {
        return new CreditPackResponse(
                pack.getId(), pack.getCode(), pack.getName(), pack.getFeature(), pack.getQuantity(), pack.getPrice());
    }
}