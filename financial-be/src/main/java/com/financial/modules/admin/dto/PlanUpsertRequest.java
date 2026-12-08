package com.financial.modules.admin.dto;

import com.financial.modules.billing.enums.BillingCycle;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

import java.math.BigDecimal;

/** Create/update payload for a plan. {@code code} is only used on creation (it is immutable afterwards). */
public record PlanUpsertRequest(
        @Size(max = 50) @Pattern(regexp = "^[A-Z0-9_]*$", message = "Code chỉ gồm chữ in hoa, số và dấu gạch dưới")
        String code,
        @NotBlank @Size(max = 255) String name,
        @Size(max = 1000) String description,
        @NotNull @DecimalMin("0") BigDecimal price,
        @NotNull BillingCycle billingCycle,
        @NotNull @Min(0) Integer ocrQuota,
        @NotNull @Min(0) Integer aiQuota,
        @NotNull @Min(0) Integer exportQuota,
        Boolean active,
        Integer sortOrder) {
}