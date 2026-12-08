package com.financial.modules.billing.initializer;

import com.financial.modules.billing.entity.CreditPack;
import com.financial.modules.billing.entity.Plan;
import com.financial.modules.billing.enums.BillingCycle;
import com.financial.modules.billing.enums.UsageFeature;
import com.financial.modules.billing.repository.CreditPackRepository;
import com.financial.modules.billing.repository.PlanRepository;
import com.financial.modules.billing.service.EntitlementService;
import com.financial.modules.user.entity.User;
import com.financial.modules.user.repository.UserRepository;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

import java.math.BigDecimal;

/** Seeds default plans / credit packs and backfills trial credits for existing users (idempotent). */
@Slf4j
@Component
@Order(2)
public class BillingDataInitializer implements ApplicationRunner {

    private final PlanRepository planRepository;
    private final CreditPackRepository creditPackRepository;
    private final UserRepository userRepository;
    private final EntitlementService entitlementService;

    public BillingDataInitializer(
            PlanRepository planRepository,
            CreditPackRepository creditPackRepository,
            UserRepository userRepository,
            EntitlementService entitlementService) {
        this.planRepository = planRepository;
        this.creditPackRepository = creditPackRepository;
        this.userRepository = userRepository;
        this.entitlementService = entitlementService;
    }

    @Override
    public void run(ApplicationArguments args) {
        seedPlan("PRO_MONTHLY", "Gói Pro tháng", "20 lượt OCR, 20 lượt AI, 20 lượt xuất tờ trình mỗi tháng",
                "299000", BillingCycle.MONTHLY, 20, 20, 20, 1);
        seedPlan("PRO_YEARLY", "Gói Pro năm", "300 lượt OCR, 300 lượt AI, 300 lượt xuất tờ trình mỗi năm (tiết kiệm ~17%)",
                "2990000", BillingCycle.YEARLY, 300, 300, 300, 2);

        seedPack("OCR_10", "Gói 10 lượt OCR", UsageFeature.OCR, 10, "99000", 1);
        seedPack("AI_10", "Gói 10 lượt AI", UsageFeature.AI, 10, "99000", 2);
        seedPack("EXPORT_10", "Gói 10 lượt xuất tờ trình", UsageFeature.EXPORT, 10, "79000", 3);

        int granted = 0;
        for (User user : userRepository.findAll()) {
            entitlementService.ensureTrialWallets(user.getId());
            granted++;
        }
        log.info("Billing initialized; trial wallets ensured for {} users", granted);
    }

    private void seedPlan(String code, String name, String description, String price, BillingCycle cycle,
                          int ocr, int ai, int export, int order) {
        if (planRepository.findByCode(code).isPresent()) {
            return;
        }
        planRepository.save(Plan.builder()
                .code(code).name(name).description(description)
                .price(new BigDecimal(price)).billingCycle(cycle)
                .ocrQuota(ocr).aiQuota(ai).exportQuota(export)
                .active(true).sortOrder(order)
                .build());
        log.info("Seeded plan {}", code);
    }

    private void seedPack(String code, String name, UsageFeature feature, int quantity, String price, int order) {
        if (creditPackRepository.findByCode(code).isPresent()) {
            return;
        }
        creditPackRepository.save(CreditPack.builder()
                .code(code).name(name).feature(feature).quantity(quantity)
                .price(new BigDecimal(price)).active(true).sortOrder(order)
                .build());
        log.info("Seeded credit pack {}", code);
    }
}