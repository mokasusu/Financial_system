package com.financial.modules.billing.dto;

import java.util.List;

public record PricingCatalogResponse(List<PlanResponse> plans, List<CreditPackResponse> creditPacks) {
}