package com.financial.modules.billing.initializer;

import com.financial.modules.billing.entity.CreditPack;
import com.financial.modules.billing.entity.PaymentOrder;
import com.financial.modules.billing.entity.Plan;
import com.financial.modules.billing.entity.Subscription;
import com.financial.modules.billing.entity.UsageLog;
import com.financial.modules.billing.enums.BillingCycle;
import com.financial.modules.billing.enums.OrderItemType;
import com.financial.modules.billing.enums.PaymentOrderStatus;
import com.financial.modules.billing.enums.SubscriptionStatus;
import com.financial.modules.billing.enums.UsageFeature;
import com.financial.modules.billing.enums.UsageSource;
import com.financial.modules.billing.enums.UsageStatus;
import com.financial.modules.billing.enums.WalletSource;
import com.financial.modules.billing.repository.CreditPackRepository;
import com.financial.modules.billing.repository.PaymentOrderRepository;
import com.financial.modules.billing.repository.PlanRepository;
import com.financial.modules.billing.repository.SubscriptionRepository;
import com.financial.modules.billing.repository.UsageLogRepository;
import com.financial.modules.billing.service.EntitlementService;
import com.financial.modules.user.entity.User;
import com.financial.modules.user.enums.AuthProvider;
import com.financial.modules.user.enums.UserRole;
import com.financial.modules.user.enums.UserStatus;
import com.financial.modules.user.repository.UserRepository;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.annotation.Order;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Seeds realistic demo accounts, subscriptions, paid orders (spread over the last 60 days)
 * and usage logs so the Admin Revenue Dashboard and User Management pages have rich data.
 * Fully idempotent by email and txn_ref.
 */
@Slf4j
@Component
@Order(4)
public class DemoBillingDataInitializer implements ApplicationRunner {

    private final boolean enabled;
    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;
    private final PlanRepository planRepository;
    private final CreditPackRepository packRepository;
    private final SubscriptionRepository subscriptionRepository;
    private final PaymentOrderRepository orderRepository;
    private final UsageLogRepository usageLogRepository;
    private final EntitlementService entitlementService;

    public DemoBillingDataInitializer(
            @Value("${app.billing.seed-demo:true}") boolean enabled,
            UserRepository userRepository,
            PasswordEncoder passwordEncoder,
            PlanRepository planRepository,
            CreditPackRepository packRepository,
            SubscriptionRepository subscriptionRepository,
            PaymentOrderRepository orderRepository,
            UsageLogRepository usageLogRepository,
            EntitlementService entitlementService) {
        this.enabled = enabled;
        this.userRepository = userRepository;
        this.passwordEncoder = passwordEncoder;
        this.planRepository = planRepository;
        this.packRepository = packRepository;
        this.subscriptionRepository = subscriptionRepository;
        this.orderRepository = orderRepository;
        this.usageLogRepository = usageLogRepository;
        this.entitlementService = entitlementService;
    }

    @Override
    @Transactional
    public void run(ApplicationArguments args) {
        if (!enabled) {
            return;
        }

        Plan proMonthly = planRepository.findByCode("PRO_MONTHLY").orElse(null);
        Plan proYearly = planRepository.findByCode("PRO_YEARLY").orElse(null);
        CreditPack ocr10 = packRepository.findByCode("OCR_10").orElse(null);
        CreditPack ai10 = packRepository.findByCode("AI_10").orElse(null);
        CreditPack export10 = packRepository.findByCode("EXPORT_10").orElse(null);
        if (proMonthly == null || proYearly == null || ocr10 == null || ai10 == null || export10 == null) {
            return;
        }

        Map<String, User> users = new HashMap<>();
        users.put("minh", ensureUser("nguyen.minh@vcb-demo.vn", "Nguyễn Văn Minh", "0912345601", UserStatus.ACTIVE));
        users.put("lan", ensureUser("tran.lan@bidv-demo.vn", "Trần Thị Lan", "0912345602", UserStatus.ACTIVE));
        users.put("hung", ensureUser("le.hung@techcom-demo.vn", "Lê Quốc Hùng", "0912345603", UserStatus.ACTIVE));
        users.put("huong", ensureUser("pham.huong@mb-demo.vn", "Phạm Thu Hương", "0912345604", UserStatus.ACTIVE));
        users.put("tuan", ensureUser("hoang.tuan@acb-demo.vn", "Hoàng Anh Tuấn", "0912345605", UserStatus.ACTIVE));
        users.put("thao", ensureUser("vo.thao@vpbank-demo.vn", "Võ Phương Thảo", "0912345606", UserStatus.ACTIVE));
        users.put("nam", ensureUser("dang.nam@sacom-demo.vn", "Đặng Hải Nam", "0912345607", UserStatus.ACTIVE));
        users.put("khanh", ensureUser("bui.khanh@hdbank-demo.vn", "Bùi Gia Khánh", "0912345608", UserStatus.LOCKED));

        // Seed orders spread across the last 60 days so both daily and monthly charts look realistic
        LocalDateTime now = LocalDateTime.now();
        int created = 0;
        created += seedPlanOrder("DEMO_ORD_001", users.get("minh"), proYearly, now.minusDays(52), true);
        created += seedPlanOrder("DEMO_ORD_002", users.get("lan"), proMonthly, now.minusDays(45), false);
        created += seedPackOrder("DEMO_ORD_003", users.get("hung"), ocr10, now.minusDays(40));
        created += seedPlanOrder("DEMO_ORD_004", users.get("huong"), proYearly, now.minusDays(34), true);
        created += seedPackOrder("DEMO_ORD_005", users.get("minh"), ai10, now.minusDays(28));
        created += seedPlanOrder("DEMO_ORD_006", users.get("tuan"), proMonthly, now.minusDays(25), true);
        created += seedPackOrder("DEMO_ORD_007", users.get("tuan"), export10, now.minusDays(22));
        created += seedPlanOrder("DEMO_ORD_008", users.get("lan"), proMonthly, now.minusDays(15), true);
        created += seedPackOrder("DEMO_ORD_009", users.get("thao"), ocr10, now.minusDays(14));
        created += seedPackOrder("DEMO_ORD_010", users.get("thao"), ai10, now.minusDays(14));
        created += seedPlanOrder("DEMO_ORD_011", users.get("hung"), proMonthly, now.minusDays(10), true);
        created += seedPackOrder("DEMO_ORD_012", users.get("huong"), ocr10, now.minusDays(8));
        created += seedPlanOrder("DEMO_ORD_013", users.get("nam"), proYearly, now.minusDays(6), true);
        created += seedPackOrder("DEMO_ORD_014", users.get("lan"), export10, now.minusDays(5));
        created += seedPackOrder("DEMO_ORD_015", users.get("nam"), ai10, now.minusDays(3));
        created += seedPlanOrder("DEMO_ORD_016", users.get("thao"), proMonthly, now.minusDays(2), true);
        created += seedPackOrder("DEMO_ORD_017", users.get("minh"), export10, now.minusDays(1));
        created += seedPackOrder("DEMO_ORD_018", users.get("hung"), ai10, now.minusHours(4));

        // Seed sample usage logs only once (when demo orders were just inserted)
        if (created > 0) {
            seedUsage(users.get("minh"), UsageFeature.OCR, 1001L, UsageSource.SUBSCRIPTION, 6);
            seedUsage(users.get("minh"), UsageFeature.AI, 2001L, UsageSource.SUBSCRIPTION, 5);
            seedUsage(users.get("minh"), UsageFeature.EXPORT, 3001L, UsageSource.SUBSCRIPTION, 3);
            seedUsage(users.get("lan"), UsageFeature.OCR, 1010L, UsageSource.SUBSCRIPTION, 4);
            seedUsage(users.get("lan"), UsageFeature.AI, 2010L, UsageSource.SUBSCRIPTION, 3);
            seedUsage(users.get("huong"), UsageFeature.OCR, 1020L, UsageSource.SUBSCRIPTION, 7);
            seedUsage(users.get("huong"), UsageFeature.AI, 2020L, UsageSource.SUBSCRIPTION, 6);
            seedUsage(users.get("huong"), UsageFeature.EXPORT, 3020L, UsageSource.SUBSCRIPTION, 4);
            seedUsage(users.get("tuan"), UsageFeature.OCR, 1030L, UsageSource.TRIAL, 3);
            seedUsage(users.get("nam"), UsageFeature.OCR, 1040L, UsageSource.SUBSCRIPTION, 5);
            seedUsage(users.get("nam"), UsageFeature.AI, 2040L, UsageSource.SUBSCRIPTION, 4);
            seedUsage(users.get("thao"), UsageFeature.OCR, 1050L, UsageSource.PURCHASED, 4);
            log.info("Seeded {} demo payment orders and sample usage logs", created);
        }
    }

    private User ensureUser(String email, String fullName, String phone, UserStatus status) {
        User user = userRepository.findByEmail(email).orElseGet(() -> userRepository.save(User.builder()
                .email(email)
                .fullName(fullName)
                .phoneNumber(phone)
                .password(passwordEncoder.encode("123456"))
                .role(UserRole.USER)
                .status(status)
                .provider(AuthProvider.LOCAL)
                .build()));
        entitlementService.ensureTrialWallets(user.getId());
        return user;
    }

    private int seedPlanOrder(String txnRef, User user, Plan plan, LocalDateTime paidAt, boolean activeSub) {
        if (orderRepository.findByTxnRefForUpdate(txnRef).isPresent()) {
            return 0;
        }
        orderRepository.save(PaymentOrder.builder()
                .userId(user.getId())
                .itemType(OrderItemType.PLAN)
                .itemId(plan.getId())
                .itemCode(plan.getCode())
                .itemName(plan.getName())
                .amount(plan.getPrice())
                .status(PaymentOrderStatus.PAID)
                .txnRef(txnRef)
                .provider("VNPAY")
                .providerTxnNo("VNP" + txnRef.substring(txnRef.length() - 6))
                .mock(false)
                .bankCode("MB")
                .bankAccountNo("0376209131")
                .bankAccountName("NGUYEN VIET SU")
                .expiresAt(paidAt.plusMinutes(10))
                .paidAt(paidAt)
                .build());

        if (activeSub && subscriptionRepository.findByUserIdAndStatus(user.getId(), SubscriptionStatus.ACTIVE).isEmpty()) {
            LocalDateTime endAt = plan.getBillingCycle() == BillingCycle.YEARLY
                    ? paidAt.plusYears(1) : paidAt.plusMonths(1);
            if (endAt.isAfter(LocalDateTime.now())) {
                subscriptionRepository.save(Subscription.builder()
                        .userId(user.getId())
                        .planId(plan.getId())
                        .planCode(plan.getCode())
                        .planName(plan.getName())
                        .status(SubscriptionStatus.ACTIVE)
                        .startAt(paidAt)
                        .endAt(endAt)
                        .limitOcr(plan.getOcrQuota())
                        .limitAi(plan.getAiQuota())
                        .limitExport(plan.getExportQuota())
                        .usedOcr(Math.min(4, plan.getOcrQuota()))
                        .usedAi(Math.min(3, plan.getAiQuota()))
                        .usedExport(Math.min(2, plan.getExportQuota()))
                        .build());
            }
        }
        return 1;
    }

    private int seedPackOrder(String txnRef, User user, CreditPack pack, LocalDateTime paidAt) {
        if (orderRepository.findByTxnRefForUpdate(txnRef).isPresent()) {
            return 0;
        }
        orderRepository.save(PaymentOrder.builder()
                .userId(user.getId())
                .itemType(OrderItemType.CREDIT)
                .itemId(pack.getId())
                .itemCode(pack.getCode())
                .itemName(pack.getName())
                .amount(pack.getPrice())
                .status(PaymentOrderStatus.PAID)
                .txnRef(txnRef)
                .provider("VNPAY")
                .providerTxnNo("VNP" + txnRef.substring(txnRef.length() - 6))
                .mock(false)
                .bankCode("MB")
                .bankAccountNo("0376209131")
                .bankAccountName("NGUYEN VIET SU")
                .expiresAt(paidAt.plusMinutes(10))
                .paidAt(paidAt)
                .build());
        entitlementService.addCredits(user.getId(), pack.getFeature(), WalletSource.PURCHASED, pack.getQuantity());
        return 1;
    }

    private void seedUsage(User user, UsageFeature feature, long baseRefId, UsageSource source, int count) {
        for (int i = 0; i < count; i++) {
            usageLogRepository.save(UsageLog.builder()
                    .userId(user.getId())
                    .feature(feature)
                    .refId(baseRefId + i)
                    .source(source)
                    .status(UsageStatus.COMMITTED)
                    .build());
        }
    }
}