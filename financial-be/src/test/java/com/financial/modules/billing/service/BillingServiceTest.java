package com.financial.modules.billing.service;

import com.financial.modules.billing.entity.Plan;
import com.financial.modules.billing.entity.Subscription;
import com.financial.modules.billing.enums.BillingCycle;
import com.financial.modules.billing.enums.SubscriptionStatus;
import com.financial.modules.billing.repository.CreditPackRepository;
import com.financial.modules.billing.repository.CreditWalletRepository;
import com.financial.modules.billing.repository.PlanRepository;
import com.financial.modules.billing.repository.SubscriptionRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.*;

class BillingServiceTest {

    private static final Long USER_ID = 42L;

    private SubscriptionRepository subscriptionRepository;
    private BillingService service;

    @BeforeEach
    void setUp() {
        subscriptionRepository = mock(SubscriptionRepository.class);
        service = new BillingService(
                mock(EntitlementService.class),
                subscriptionRepository,
                mock(CreditWalletRepository.class),
                mock(PlanRepository.class),
                mock(CreditPackRepository.class));
        when(subscriptionRepository.save(any(Subscription.class))).thenAnswer(i -> i.getArgument(0));
    }

    @Test
    void activatePlanStacksQuotasAndExtendsExpiryWhenActiveSubscriptionExists() {
        LocalDateTime originalEnd = LocalDateTime.now().plusDays(15);
        Subscription existing = Subscription.builder()
                .id(1L).userId(USER_ID).planId(1L).planCode("PRO_MONTHLY").planName("Gói Pro tháng")
                .status(SubscriptionStatus.ACTIVE)
                .startAt(LocalDateTime.now().minusDays(15)).endAt(originalEnd)
                .limitOcr(20).usedOcr(5)
                .limitAi(20).usedAi(2)
                .limitExport(20).usedExport(1)
                .build();
        when(subscriptionRepository.findValidForUpdate(eq(USER_ID), eq(SubscriptionStatus.ACTIVE), any()))
                .thenReturn(List.of(existing));

        Plan proYearly = Plan.builder()
                .id(2L).code("PRO_YEARLY").name("Gói Pro năm").price(new BigDecimal("2990000"))
                .billingCycle(BillingCycle.YEARLY).ocrQuota(300).aiQuota(300).exportQuota(300).build();

        Subscription result = service.activatePlan(USER_ID, proYearly);

        assertSame(existing, result);
        assertEquals("PRO_YEARLY", result.getPlanCode());
        assertEquals(320, result.getLimitOcr());
        assertEquals(320, result.getLimitAi());
        assertEquals(320, result.getLimitExport());
        assertEquals(5, result.getUsedOcr());
        assertEquals(originalEnd.plusYears(1), result.getEndAt());
    }

    @Test
    void activatePlanCreatesFreshSubscriptionWhenNoneActive() {
        when(subscriptionRepository.findValidForUpdate(eq(USER_ID), eq(SubscriptionStatus.ACTIVE), any()))
                .thenReturn(List.of());
        Plan proMonthly = Plan.builder()
                .id(1L).code("PRO_MONTHLY").name("Gói Pro tháng").price(new BigDecimal("299000"))
                .billingCycle(BillingCycle.MONTHLY).ocrQuota(20).aiQuota(20).exportQuota(20).build();

        Subscription result = service.activatePlan(USER_ID, proMonthly);

        assertEquals("PRO_MONTHLY", result.getPlanCode());
        assertEquals(20, result.getLimitOcr());
        assertEquals(0, result.getUsedOcr());
        assertTrue(result.getEndAt().isAfter(LocalDateTime.now().plusDays(25)));
    }
}
