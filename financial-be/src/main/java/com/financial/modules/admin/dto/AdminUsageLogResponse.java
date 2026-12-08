package com.financial.modules.admin.dto;

import com.financial.modules.billing.entity.UsageLog;
import com.financial.modules.billing.enums.UsageFeature;
import com.financial.modules.billing.enums.UsageSource;
import com.financial.modules.billing.enums.UsageStatus;

import java.time.LocalDateTime;

public record AdminUsageLogResponse(
        Long id, UsageFeature feature, Long refId, UsageSource source, UsageStatus status, LocalDateTime createdAt) {

    public static AdminUsageLogResponse from(UsageLog l) {
        return new AdminUsageLogResponse(l.getId(), l.getFeature(), l.getRefId(), l.getSource(), l.getStatus(), l.getCreatedAt());
    }
}