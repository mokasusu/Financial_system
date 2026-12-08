package com.financial.modules.admin.dto;

import com.financial.modules.billing.dto.BillingSummaryResponse;
import com.financial.modules.user.entity.User;
import com.financial.modules.user.enums.AuthProvider;
import com.financial.modules.user.enums.UserRole;
import com.financial.modules.user.enums.UserStatus;

import java.time.LocalDateTime;

public record AdminUserResponse(
        Long id,
        String fullName,
        String email,
        String phoneNumber,
        UserRole role,
        UserStatus status,
        AuthProvider provider,
        LocalDateTime createdAt,
        BillingSummaryResponse billing) {

    public static AdminUserResponse from(User u, BillingSummaryResponse billing) {
        return new AdminUserResponse(u.getId(), u.getFullName(), u.getEmail(), u.getPhoneNumber(),
                u.getRole(), u.getStatus(), u.getProvider(), u.getCreatedAt(), billing);
    }
}