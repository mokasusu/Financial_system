package com.financial.modules.admin.dto;

import com.financial.modules.user.enums.UserRole;
import jakarta.validation.constraints.NotNull;

public record UserRoleUpdateRequest(@NotNull UserRole role) {
}