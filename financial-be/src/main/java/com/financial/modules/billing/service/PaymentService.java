package com.financial.modules.billing.service;

import com.financial.modules.billing.dto.CreateOrderRequest;
import com.financial.modules.billing.dto.PaymentOrderResponse;
import com.financial.modules.billing.entity.CreditPack;
import com.financial.modules.billing.entity.PaymentOrder;
import com.financial.modules.billing.entity.Plan;
import com.financial.modules.billing.entity.Subscription;
import com.financial.modules.billing.enums.OrderItemType;
import com.financial.modules.billing.enums.PaymentOrderStatus;
import com.financial.modules.billing.enums.SubscriptionStatus;
import com.financial.modules.billing.enums.WalletSource;
import com.financial.modules.billing.payment.PaymentGateway;
import com.financial.modules.billing.repository.CreditPackRepository;
import com.financial.modules.billing.repository.PaymentOrderRepository;
import com.financial.modules.billing.repository.PlanRepository;
import com.financial.modules.billing.repository.SubscriptionRepository;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@Slf4j
@Service
public class PaymentService {

    private static final DateTimeFormatter REF_TIME = DateTimeFormatter.ofPattern("yyMMddHHmmss");

    private final PaymentOrderRepository orderRepository;
    private final PlanRepository planRepository;
    private final CreditPackRepository packRepository;
    private final SubscriptionRepository subscriptionRepository;
    private final BillingService billingService;
    private final EntitlementService entitlementService;
    private final PaymentGateway paymentGateway;
    private final int expireMinutes;

    public PaymentService(
            PaymentOrderRepository orderRepository,
            PlanRepository planRepository,
            CreditPackRepository packRepository,
            SubscriptionRepository subscriptionRepository,
            BillingService billingService,
            EntitlementService entitlementService,
            PaymentGateway paymentGateway,
            @Value("${app.payment.order-expire-minutes:10}") int expireMinutes) {
        this.orderRepository = orderRepository;
        this.planRepository = planRepository;
        this.packRepository = packRepository;
        this.subscriptionRepository = subscriptionRepository;
        this.billingService = billingService;
        this.entitlementService = entitlementService;
        this.paymentGateway = paymentGateway;
        this.expireMinutes = expireMinutes;
    }

    @Transactional
    public PaymentOrderResponse createOrder(Long userId, CreateOrderRequest request) {
        String itemCode;
        String itemName;
        BigDecimal amount;

        if (request.itemType() == OrderItemType.PLAN) {
            Plan plan = planRepository.findById(request.itemId())
                    .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy gói cước ID: " + request.itemId()));
            if (!Boolean.TRUE.equals(plan.getActive())) {
                throw new IllegalArgumentException("Gói cước này hiện không mở bán");
            }
            itemCode = plan.getCode();
            itemName = plan.getName();
            amount = plan.getPrice();
        } else {
            CreditPack pack = packRepository.findById(request.itemId())
                    .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy gói lượt ID: " + request.itemId()));
            if (!Boolean.TRUE.equals(pack.getActive())) {
                throw new IllegalArgumentException("Gói lượt này hiện không mở bán");
            }
            itemCode = pack.getCode();
            itemName = pack.getName();
            amount = pack.getPrice();
        }

        LocalDateTime now = LocalDateTime.now();
        String txnRef = "FS" + now.format(REF_TIME) + UUID.randomUUID().toString().substring(0, 6).toUpperCase();

        PaymentOrder order = PaymentOrder.builder()
                .userId(userId)
                .itemType(request.itemType())
                .itemId(request.itemId())
                .itemCode(itemCode)
                .itemName(itemName)
                .amount(amount)
                .status(PaymentOrderStatus.PENDING)
                .txnRef(txnRef)
                .provider(paymentGateway.providerName())
                .mock(paymentGateway.isMock())
                .expiresAt(now.plusMinutes(expireMinutes))
                .build();

        PaymentGateway.QrCheckoutData qr = paymentGateway.createQrCheckout(order);
        order.setQrPayload(qr.qrPayload());
        order.setQrImageUrl(qr.qrImageUrl());
        order.setBankCode(qr.bankCode());
        order.setBankAccountNo(qr.bankAccountNo());
        order.setBankAccountName(qr.bankAccountName());

        PaymentOrder saved = orderRepository.save(order);
        log.info("Created payment order {} txnRef={} user={} item={} amount={}",
                saved.getId(), txnRef, userId, itemCode, amount);
        return PaymentOrderResponse.from(saved);
    }

    @Transactional
    public PaymentOrderResponse getOrder(Long userId, Long orderId) {
        PaymentOrder order = orderRepository.findByIdAndUserId(orderId, userId)
                .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy đơn thanh toán #" + orderId));
        if (order.getStatus() == PaymentOrderStatus.PENDING && order.getExpiresAt().isBefore(LocalDateTime.now())) {
            order.setStatus(PaymentOrderStatus.EXPIRED);
            orderRepository.save(order);
        }
        return PaymentOrderResponse.from(order);
    }

    @Transactional(readOnly = true)
    public Page<PaymentOrderResponse> listOrders(Long userId, Pageable pageable) {
        return orderRepository.findByUserIdOrderByIdDesc(userId, pageable).map(PaymentOrderResponse::from);
    }

    /**
     * Simulates a VNPay IPN callback for the user's own order (only allowed when mock mode is active).
     * Goes through the exact same signature verification and idempotent fulfillment path as a real IPN.
     */
    @Transactional
    public PaymentOrderResponse mockPay(Long userId, Long orderId, boolean success) {
        if (!paymentGateway.isMock()) {
            throw new IllegalArgumentException("Thanh toán giả lập đang bị tắt trên môi trường này");
        }
        PaymentOrder order = orderRepository.findByIdAndUserId(orderId, userId)
                .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy đơn thanh toán #" + orderId));
        Map<String, String> ipnParams = paymentGateway.buildMockIpnParams(order, success);
        IpnResult result = processIpn(ipnParams);
        if (!"00".equals(result.rspCode()) && !"02".equals(result.rspCode())) {
            throw new IllegalArgumentException(result.message());
        }
        PaymentOrder refreshed = orderRepository.findByIdAndUserId(orderId, userId).orElse(order);
        return PaymentOrderResponse.from(refreshed);
    }

    /**
     * Unified VNPay IPN handler (used by both the real webhook endpoint and mock-pay).
     * Verifies HMAC-SHA512 signature, locks the order row, enforces idempotency and fulfills atomically.
     */
    @Transactional
    public IpnResult processIpn(Map<String, String> params) {
        if (!paymentGateway.verifyIpnSignature(params)) {
            log.warn("Rejected VNPay IPN with invalid signature");
            return new IpnResult("97", "Invalid checksum");
        }

        String txnRef = params.get("vnp_TxnRef");
        if (txnRef == null || txnRef.isBlank()) {
            return new IpnResult("01", "Order not found");
        }

        PaymentOrder order = orderRepository.findByTxnRefForUpdate(txnRef).orElse(null);
        if (order == null) {
            return new IpnResult("01", "Order not found");
        }

        // Amount verification (VNPay sends amount * 100)
        long expectedVnpAmount = order.getAmount().longValue() * 100L;
        long receivedVnpAmount;
        try {
            receivedVnpAmount = Long.parseLong(params.getOrDefault("vnp_Amount", "-1"));
        } catch (NumberFormatException e) {
            return new IpnResult("04", "Invalid amount");
        }
        if (receivedVnpAmount != expectedVnpAmount) {
            return new IpnResult("04", "Invalid amount");
        }

        // Idempotency: already finalized
        if (order.getStatus() == PaymentOrderStatus.PAID) {
            return new IpnResult("02", "Order already confirmed");
        }
        if (order.getStatus() == PaymentOrderStatus.EXPIRED || order.getExpiresAt().isBefore(LocalDateTime.now())) {
            order.setStatus(PaymentOrderStatus.EXPIRED);
            orderRepository.save(order);
            return new IpnResult("15", "Đơn thanh toán đã hết hạn");
        }
        if (order.getStatus() == PaymentOrderStatus.FAILED) {
            return new IpnResult("02", "Order already failed");
        }

        String responseCode = params.get("vnp_ResponseCode");
        String transactionStatus = params.get("vnp_TransactionStatus");
        String txnNo = params.get("vnp_TransactionNo");
        order.setProviderTxnNo(txnNo);

        if ("00".equals(responseCode) && ("00".equals(transactionStatus) || transactionStatus == null)) {
            fulfillOrder(order);
            order.setStatus(PaymentOrderStatus.PAID);
            order.setPaidAt(LocalDateTime.now());
            orderRepository.save(order);
            log.info("Order {} txnRef={} PAID and fulfilled for user {}", order.getId(), txnRef, order.getUserId());
            return new IpnResult("00", "Confirm Success");
        }

        order.setStatus(PaymentOrderStatus.FAILED);
        orderRepository.save(order);
        log.info("Order {} txnRef={} marked FAILED (code={})", order.getId(), txnRef, responseCode);
        return new IpnResult("00", "Confirm Failure");
    }

    private void fulfillOrder(PaymentOrder order) {
        if (order.getItemType() == OrderItemType.PLAN) {
            Plan plan = planRepository.findById(order.getItemId())
                    .orElseThrow(() -> new IllegalStateException("Plan missing for order " + order.getId()));
            List<Subscription> active = subscriptionRepository
                    .findByUserIdAndStatus(order.getUserId(), SubscriptionStatus.ACTIVE);
            LocalDateTime now = LocalDateTime.now();
            for (Subscription s : active) {
                s.setStatus(SubscriptionStatus.CANCELLED);
                if (s.getEndAt().isAfter(now)) {
                    s.setEndAt(now);
                }
            }
            subscriptionRepository.saveAll(active);
            billingService.activatePlan(order.getUserId(), plan);
        } else {
            CreditPack pack = packRepository.findById(order.getItemId())
                    .orElseThrow(() -> new IllegalStateException("Credit pack missing for order " + order.getId()));
            entitlementService.addCredits(order.getUserId(), pack.getFeature(), WalletSource.PURCHASED, pack.getQuantity());
        }
    }

    @Transactional
    public int expireOverdueOrders() {
        return orderRepository.expirePendingOrders(
                PaymentOrderStatus.PENDING, PaymentOrderStatus.EXPIRED, LocalDateTime.now());
    }

    public record IpnResult(String rspCode, String message) {
    }
}