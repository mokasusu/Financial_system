package com.financial.modules.admin.dto;

import jakarta.validation.constraints.NotNull;

public record AssignPlanRequest(@NotNull Long planId) {
}