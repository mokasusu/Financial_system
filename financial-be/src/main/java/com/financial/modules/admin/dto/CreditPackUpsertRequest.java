package com.financial.modules.admin.dto;

import com.financial.modules.billing.enums.UsageFeature;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

import java.math.BigDecimal;

public record CreditPackUpsertRequest(
        @Size(max = 50) @Pattern(regexp = "^[A-Z0-9_]*$", message = "Code chỉ gồm chữ in hoa, số và dấu gạch dưới")
        String code,
        @NotBlank @Size(max = 255) String name,
        @NotNull UsageFeature feature,
        @NotNull @Min(1) Integer quantity,
        @NotNull @DecimalMin("0") BigDecimal price,
        Boolean active,
        Integer sortOrder) {
}