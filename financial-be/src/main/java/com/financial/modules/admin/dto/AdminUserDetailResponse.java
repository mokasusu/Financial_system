package com.financial.modules.admin.dto;

import java.util.List;

public record AdminUserDetailResponse(AdminUserResponse user, List<AdminUsageLogResponse> recentUsage) {
}