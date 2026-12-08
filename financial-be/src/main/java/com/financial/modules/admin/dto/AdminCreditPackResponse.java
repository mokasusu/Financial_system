package com.financial.modules.admin.dto;

import com.financial.modules.billing.entity.CreditPack;
import com.financial.modules.billing.enums.UsageFeature;

import java.math.BigDecimal;

public record AdminCreditPackResponse(
        Long id, String code, String name, UsageFeature feature, int quantity, BigDecimal price,
        boolean active, int sortOrder) {

    public static AdminCreditPackResponse from(CreditPack p) {
        return new AdminCreditPackResponse(p.getId(), p.getCode(), p.getName(), p.getFeature(), p.getQuantity(),
                p.getPrice(), Boolean.TRUE.equals(p.getActive()), p.getSortOrder() == null ? 0 : p.getSortOrder());
    }
}