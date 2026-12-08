package com.financial.modules.billing.service;

import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Slf4j
@Component
public class PaymentOrderExpirationScheduler {

    private final PaymentService paymentService;

    public PaymentOrderExpirationScheduler(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    @Scheduled(fixedDelayString = "${app.payment.expire-sweep-ms:60000}")
    public void expirePendingOrders() {
        int count = paymentService.expireOverdueOrders();
        if (count > 0) {
            log.info("Expired {} overdue pending payment orders", count);
        }
    }
}