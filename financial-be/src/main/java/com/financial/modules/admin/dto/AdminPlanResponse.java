package com.financial.modules.admin.dto;

import com.financial.modules.billing.entity.Plan;
import com.financial.modules.billing.enums.BillingCycle;

import java.math.BigDecimal;

public record AdminPlanResponse(
        Long id, String code, String name, String description, BigDecimal price, BillingCycle billingCycle,
        int ocrQuota, int aiQuota, int exportQuota, boolean active, int sortOrder) {

    public static AdminPlanResponse from(Plan p) {
        return new AdminPlanResponse(p.getId(), p.getCode(), p.getName(), p.getDescription(), p.getPrice(),
                p.getBillingCycle(), p.getOcrQuota(), p.getAiQuota(), p.getExportQuota(),
                Boolean.TRUE.equals(p.getActive()), p.getSortOrder() == null ? 0 : p.getSortOrder());
    }
}