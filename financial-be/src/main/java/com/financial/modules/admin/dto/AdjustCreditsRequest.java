package com.financial.modules.admin.dto;

import com.financial.modules.billing.enums.UsageFeature;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

/** Positive quantity adds credits, negative removes (never below zero). */
public record AdjustCreditsRequest(
        @NotNull UsageFeature feature,
        @NotNull Integer quantity,
        @NotBlank @Size(max = 500) String reason) {
}