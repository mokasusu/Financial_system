package com.financial.modules.billing.dto;

import com.financial.modules.billing.entity.Plan;
import com.financial.modules.billing.enums.BillingCycle;

import java.math.BigDecimal;

public record PlanResponse(
        Long id,
        String code,
        String name,
        String description,
        BigDecimal price,
        BillingCycle billingCycle,
        int ocrQuota,
        int aiQuota,
        int exportQuota) {

    public static PlanResponse from(Plan plan) {
        return new PlanResponse(
                plan.getId(), plan.getCode(), plan.getName(), plan.getDescription(), plan.getPrice(),
                plan.getBillingCycle(), plan.getOcrQuota(), plan.getAiQuota(), plan.getExportQuota());
    }
}