package com.financial.modules.billing.service;

import com.financial.modules.billing.dto.CreateOrderRequest;
import com.financial.modules.billing.dto.PaymentOrderResponse;
import com.financial.modules.billing.entity.CreditPack;
import com.financial.modules.billing.entity.PaymentOrder;
import com.financial.modules.billing.entity.Plan;
import com.financial.modules.billing.entity.Subscription;
import com.financial.modules.billing.enums.BillingCycle;
import com.financial.modules.billing.enums.OrderItemType;
import com.financial.modules.billing.enums.PaymentOrderStatus;
import com.financial.modules.billing.enums.SubscriptionStatus;
import com.financial.modules.billing.enums.UsageFeature;
import com.financial.modules.billing.enums.WalletSource;
import com.financial.modules.billing.payment.MockVnPayGateway;
import com.financial.modules.billing.repository.CreditPackRepository;
import com.financial.modules.billing.repository.PaymentOrderRepository;
import com.financial.modules.billing.repository.PlanRepository;
import com.financial.modules.billing.repository.SubscriptionRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.*;

class PaymentServiceTest {

    private static final Long USER_ID = 10L;

    private PaymentOrderRepository orderRepository;
    private PlanRepository planRepository;
    private CreditPackRepository packRepository;
    private SubscriptionRepository subscriptionRepository;
    private BillingService billingService;
    private EntitlementService entitlementService;
    private MockVnPayGateway gateway;
    private PaymentService service;

    private Plan plan;
    private CreditPack pack;

    @BeforeEach
    void setUp() {
        orderRepository = mock(PaymentOrderRepository.class);
        planRepository = mock(PlanRepository.class);
        packRepository = mock(CreditPackRepository.class);
        subscriptionRepository = mock(SubscriptionRepository.class);
        billingService = mock(BillingService.class);
        entitlementService = mock(EntitlementService.class);
        gateway = new MockVnPayGateway(true, "MOCKVNPAY", "TEST_SECRET_KEY",
                "http://localhost:3000/billing", "MB", "0376209131", "NGUYEN VIET SU");
        service = new PaymentService(orderRepository, planRepository, packRepository,
                subscriptionRepository, billingService, entitlementService, gateway, 10);

        plan = Plan.builder().id(1L).code("PRO_MONTHLY").name("Gói Pro tháng")
                .price(new BigDecimal("299000")).billingCycle(BillingCycle.MONTHLY)
                .ocrQuota(20).aiQuota(20).exportQuota(20).active(true).build();
        pack = CreditPack.builder().id(2L).code("OCR_10").name("Gói 10 lượt OCR")
                .feature(UsageFeature.OCR).quantity(10).price(new BigDecimal("99000")).active(true).build();

        when(planRepository.findById(1L)).thenReturn(Optional.of(plan));
        when(packRepository.findById(2L)).thenReturn(Optional.of(pack));
        when(subscriptionRepository.findByUserIdAndStatus(USER_ID, SubscriptionStatus.ACTIVE)).thenReturn(List.of());
        when(orderRepository.save(any(PaymentOrder.class))).thenAnswer(i -> {
            PaymentOrder o = i.getArgument(0);
            if (o.getId() == null) o.setId(50L);
            return o;
        });
    }

    private PaymentOrder pendingOrder(OrderItemType type, Long itemId, String code, BigDecimal amount) {
        return PaymentOrder.builder()
                .id(50L).userId(USER_ID).itemType(type).itemId(itemId).itemCode(code).itemName(code)
                .amount(amount).status(PaymentOrderStatus.PENDING).txnRef("FS261208ABCDEF")
                .provider("VNPAY").mock(true)
                .expiresAt(LocalDateTime.now().plusMinutes(10))
                .build();
    }

    @Test
    void createOrderGeneratesVietQrForConfiguredMbAccount() {
        PaymentOrderResponse res = service.createOrder(USER_ID, new CreateOrderRequest(OrderItemType.PLAN, 1L));

        assertEquals(PaymentOrderStatus.PENDING, res.status());
        assertEquals("MB", res.bankCode());
        assertEquals("0376209131", res.bankAccountNo());
        assertEquals("NGUYEN VIET SU", res.bankAccountName());
        assertTrue(res.qrImageUrl().contains("MB-0376209131"));
        assertTrue(res.qrPayload().contains("vnp_SecureHash="));
    }

    @Test
    void mockPayPlanActivatesSubscriptionAndMarksOrderPaid() {
        PaymentOrder order = pendingOrder(OrderItemType.PLAN, 1L, "PRO_MONTHLY", new BigDecimal("299000"));
        when(orderRepository.findByIdAndUserId(50L, USER_ID)).thenReturn(Optional.of(order));
        when(orderRepository.findByTxnRefForUpdate(order.getTxnRef())).thenReturn(Optional.of(order));
        when(billingService.activatePlan(USER_ID, plan)).thenReturn(Subscription.builder().id(99L).build());

        PaymentOrderResponse res = service.mockPay(USER_ID, 50L, true);

        assertEquals(PaymentOrderStatus.PAID, res.status());
        assertNotNull(res.paidAt());
        verify(billingService, times(1)).activatePlan(USER_ID, plan);
    }

    @Test
    void mockPayCreditPackAddsPurchasedCredits() {
        PaymentOrder order = pendingOrder(OrderItemType.CREDIT, 2L, "OCR_10", new BigDecimal("99000"));
        when(orderRepository.findByIdAndUserId(50L, USER_ID)).thenReturn(Optional.of(order));
        when(orderRepository.findByTxnRefForUpdate(order.getTxnRef())).thenReturn(Optional.of(order));

        PaymentOrderResponse res = service.mockPay(USER_ID, 50L, true);

        assertEquals(PaymentOrderStatus.PAID, res.status());
        verify(entitlementService, times(1)).addCredits(USER_ID, UsageFeature.OCR, WalletSource.PURCHASED, 10);
    }

    @Test
    void duplicateIpnIsIdempotentAndDoesNotDoubleCredit() {
        PaymentOrder order = pendingOrder(OrderItemType.CREDIT, 2L, "OCR_10", new BigDecimal("99000"));
        when(orderRepository.findByTxnRefForUpdate(order.getTxnRef())).thenReturn(Optional.of(order));

        Map<String, String> ipn = gateway.buildMockIpnParams(order, true);
        PaymentService.IpnResult first = service.processIpn(ipn);
        PaymentService.IpnResult second = service.processIpn(ipn);

        assertEquals("00", first.rspCode());
        assertEquals("02", second.rspCode());
        verify(entitlementService, times(1)).addCredits(USER_ID, UsageFeature.OCR, WalletSource.PURCHASED, 10);
    }

    @Test
    void expiredOrderCannotBeFulfilled() {
        PaymentOrder order = pendingOrder(OrderItemType.CREDIT, 2L, "OCR_10", new BigDecimal("99000"));
        order.setExpiresAt(LocalDateTime.now().minusMinutes(1));
        when(orderRepository.findByTxnRefForUpdate(order.getTxnRef())).thenReturn(Optional.of(order));

        Map<String, String> ipn = gateway.buildMockIpnParams(order, true);
        PaymentService.IpnResult res = service.processIpn(ipn);

        assertEquals("15", res.rspCode());
        assertEquals(PaymentOrderStatus.EXPIRED, order.getStatus());
        verify(entitlementService, never()).addCredits(any(), any(), any(), anyInt());
    }

    @Test
    void invalidSignatureIsRejected() {
        PaymentOrder order = pendingOrder(OrderItemType.CREDIT, 2L, "OCR_10", new BigDecimal("99000"));
        Map<String, String> ipn = new HashMap<>(gateway.buildMockIpnParams(order, true));
        ipn.put("vnp_SecureHash", "tampered_signature");

        PaymentService.IpnResult res = service.processIpn(ipn);

        assertEquals("97", res.rspCode());
        verify(orderRepository, never()).findByTxnRefForUpdate(any());
    }

    @Test
    void mockPayFailureMarksOrderFailedWithoutCrediting() {
        PaymentOrder order = pendingOrder(OrderItemType.CREDIT, 2L, "OCR_10", new BigDecimal("99000"));
        when(orderRepository.findByIdAndUserId(50L, USER_ID)).thenReturn(Optional.of(order));
        when(orderRepository.findByTxnRefForUpdate(order.getTxnRef())).thenReturn(Optional.of(order));

        PaymentOrderResponse res = service.mockPay(USER_ID, 50L, false);

        assertEquals(PaymentOrderStatus.FAILED, res.status());
        verify(entitlementService, never()).addCredits(any(), any(), any(), anyInt());
    }
}