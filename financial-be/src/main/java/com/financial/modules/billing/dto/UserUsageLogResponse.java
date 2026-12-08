package com.financial.modules.billing.dto;

import com.financial.modules.billing.entity.UsageLog;
import com.financial.modules.billing.enums.UsageFeature;
import com.financial.modules.billing.enums.UsageSource;
import com.financial.modules.billing.enums.UsageStatus;

import java.time.LocalDateTime;

public record UserUsageLogResponse(
        Long id,
        UsageFeature feature,
        Long refId,
        UsageSource source,
        UsageStatus status,
        LocalDateTime createdAt) {

    public static UserUsageLogResponse from(UsageLog l) {
        return new UserUsageLogResponse(
                l.getId(), l.getFeature(), l.getRefId(), l.getSource(), l.getStatus(), l.getCreatedAt());
    }
}