package com.financial.modules.billing.service;

import com.financial.modules.billing.enums.SubscriptionStatus;
import com.financial.modules.billing.repository.SubscriptionRepository;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;

/**
 * Periodically marks ended subscriptions as EXPIRED. Unused quota never rolls over.
 */
@Slf4j
@Component
public class SubscriptionLifecycleScheduler {

    private final SubscriptionRepository subscriptionRepository;

    public SubscriptionLifecycleScheduler(SubscriptionRepository subscriptionRepository) {
        this.subscriptionRepository = subscriptionRepository;
    }

    @Scheduled(fixedDelayString = "${app.billing.subscription-sweep-ms:300000}")
    @Transactional
    public void expireEndedSubscriptions() {
        int count = subscriptionRepository.expireOverdue(
                SubscriptionStatus.ACTIVE, SubscriptionStatus.EXPIRED, LocalDateTime.now());
        if (count > 0) {
            log.info("Marked {} overdue subscriptions as EXPIRED", count);
        }
    }
}