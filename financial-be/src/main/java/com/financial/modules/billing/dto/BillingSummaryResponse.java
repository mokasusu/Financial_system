package com.financial.modules.billing.dto;

import com.financial.modules.billing.enums.UsageFeature;

import java.time.LocalDateTime;
import java.util.List;

/** Snapshot of what a user can still consume, split by where the credits come from. */
public record BillingSummaryResponse(
        SubscriptionInfo subscription,
        List<FeatureBalance> features) {

    public record SubscriptionInfo(
            Long id,
            String planCode,
            String planName,
            LocalDateTime startAt,
            LocalDateTime endAt,
            boolean autoRenew) {
    }

    public record FeatureBalance(
            UsageFeature feature,
            int subscriptionLimit,
            int subscriptionUsed,
            int subscriptionRemaining,
            int trialRemaining,
            int purchasedRemaining,
            int totalRemaining) {
    }
}