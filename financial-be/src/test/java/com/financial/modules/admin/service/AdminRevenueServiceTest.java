package com.financial.modules.admin.service;

import com.financial.modules.admin.dto.AdminRevenueSummaryResponse;
import com.financial.modules.billing.entity.PaymentOrder;
import com.financial.modules.billing.enums.OrderItemType;
import com.financial.modules.billing.enums.PaymentOrderStatus;
import com.financial.modules.billing.enums.SubscriptionStatus;
import com.financial.modules.billing.enums.UsageFeature;
import com.financial.modules.billing.repository.PaymentOrderRepository;
import com.financial.modules.billing.repository.SubscriptionRepository;
import com.financial.modules.billing.repository.UsageLogRepository;
import com.financial.modules.user.entity.User;
import com.financial.modules.user.repository.UserRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.*;

class AdminRevenueServiceTest {

    private PaymentOrderRepository orderRepository;
    private SubscriptionRepository subscriptionRepository;
    private UsageLogRepository usageLogRepository;
    private UserRepository userRepository;
    private AdminRevenueService service;

    @BeforeEach
    void setUp() {
        orderRepository = mock(PaymentOrderRepository.class);
        subscriptionRepository = mock(SubscriptionRepository.class);
        usageLogRepository = mock(UsageLogRepository.class);
        userRepository = mock(UserRepository.class);
        service = new AdminRevenueService(orderRepository, subscriptionRepository, usageLogRepository, userRepository);
    }

    @Test
    void summaryMatchesPaidOrdersTotalsAndBreakdown() {
        LocalDateTime d1 = LocalDateTime.of(2026, 12, 1, 10, 0);
        LocalDateTime d2 = LocalDateTime.of(2026, 12, 2, 15, 0);
        List<PaymentOrder> paid = List.of(
                PaymentOrder.builder().id(1L).userId(10L).itemType(OrderItemType.PLAN)
                        .itemCode("PRO_MONTHLY").itemName("Pro Tháng").amount(new BigDecimal("299000"))
                        .status(PaymentOrderStatus.PAID).mock(true).paidAt(d1).build(),
                PaymentOrder.builder().id(2L).userId(10L).itemType(OrderItemType.CREDIT)
                        .itemCode("OCR_10").itemName("10 OCR").amount(new BigDecimal("99000"))
                        .status(PaymentOrderStatus.PAID).mock(true).paidAt(d2).build(),
                PaymentOrder.builder().id(3L).userId(20L).itemType(OrderItemType.PLAN)
                        .itemCode("PRO_YEARLY").itemName("Pro Năm").amount(new BigDecimal("2990000"))
                        .status(PaymentOrderStatus.PAID).mock(true).paidAt(d2).build()
        );
        when(orderRepository.findPaidForRevenue(eq(PaymentOrderStatus.PAID), eq(Boolean.TRUE), any(), any()))
                .thenReturn(paid);
        when(subscriptionRepository.countActive(eq(SubscriptionStatus.ACTIVE), any())).thenReturn(2L);
        when(userRepository.count()).thenReturn(10L);
        when(userRepository.findAllById(any())).thenReturn(List.of(
                User.builder().id(10L).email("a@x.com").fullName("A").build(),
                User.builder().id(20L).email("b@x.com").fullName("B").build()));
        when(usageLogRepository.countActiveUsageByFeature()).thenReturn(List.of(
                new Object[]{UsageFeature.OCR, 12L},
                new Object[]{UsageFeature.AI, 5L}));

        AdminRevenueSummaryResponse res = service.getSummary("MOCK", null, null);

        assertEquals(new BigDecimal("3388000"), res.totalRevenue());
        assertEquals(new BigDecimal("3289000"), res.planRevenue());
        assertEquals(new BigDecimal("99000"), res.creditRevenue());
        assertEquals(3L, res.paidOrdersCount());
        assertEquals(2L, res.activeSubscriptionsCount());
        assertEquals(2L, res.payingUsersCount());
        assertEquals(20.0, res.conversionRatePercent());
        assertEquals(2, res.dailyRevenue().size());
        assertEquals(1, res.monthlyRevenue().size());
        assertEquals("PRO_YEARLY", res.byItem().get(0).itemCode());
        assertEquals("b@x.com", res.topUsers().get(0).email());
        assertEquals(12L, res.usageByFeature().stream()
                .filter(u -> u.feature() == UsageFeature.OCR).findFirst().orElseThrow().count());
    }
}