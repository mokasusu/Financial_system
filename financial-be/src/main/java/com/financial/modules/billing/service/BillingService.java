package com.financial.modules.billing.service;

import com.financial.modules.billing.dto.BillingSummaryResponse;
import com.financial.modules.billing.dto.BillingSummaryResponse.FeatureBalance;
import com.financial.modules.billing.dto.BillingSummaryResponse.SubscriptionInfo;
import com.financial.modules.billing.dto.CreditPackResponse;
import com.financial.modules.billing.dto.PlanResponse;
import com.financial.modules.billing.dto.PricingCatalogResponse;
import com.financial.modules.billing.entity.CreditWallet;
import com.financial.modules.billing.entity.Plan;
import com.financial.modules.billing.entity.Subscription;
import com.financial.modules.billing.enums.BillingCycle;
import com.financial.modules.billing.enums.SubscriptionStatus;
import com.financial.modules.billing.enums.UsageFeature;
import com.financial.modules.billing.enums.WalletSource;
import com.financial.modules.billing.repository.CreditPackRepository;
import com.financial.modules.billing.repository.CreditWalletRepository;
import com.financial.modules.billing.repository.PlanRepository;
import com.financial.modules.billing.repository.SubscriptionRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

@Service
public class BillingService {

    private final EntitlementService entitlementService;
    private final SubscriptionRepository subscriptionRepository;
    private final CreditWalletRepository walletRepository;
    private final PlanRepository planRepository;
    private final CreditPackRepository creditPackRepository;

    public BillingService(
            EntitlementService entitlementService,
            SubscriptionRepository subscriptionRepository,
            CreditWalletRepository walletRepository,
            PlanRepository planRepository,
            CreditPackRepository creditPackRepository) {
        this.entitlementService = entitlementService;
        this.subscriptionRepository = subscriptionRepository;
        this.walletRepository = walletRepository;
        this.planRepository = planRepository;
        this.creditPackRepository = creditPackRepository;
    }

    @Transactional
    public BillingSummaryResponse getSummary(Long userId) {
        entitlementService.ensureTrialWallets(userId);

        List<Subscription> valid = subscriptionRepository.findValid(userId, SubscriptionStatus.ACTIVE, LocalDateTime.now());
        List<CreditWallet> wallets = walletRepository.findByUserId(userId);

        SubscriptionInfo info = valid.isEmpty() ? null : toInfo(valid.get(0));

        List<FeatureBalance> balances = new ArrayList<>();
        for (UsageFeature feature : UsageFeature.values()) {
            int limit = valid.stream().mapToInt(s -> s.limitFor(feature)).sum();
            int used = valid.stream().mapToInt(s -> s.usedFor(feature)).sum();
            int remaining = valid.stream().mapToInt(s -> s.remainingFor(feature)).sum();
            int trial = walletBalance(wallets, feature, WalletSource.TRIAL);
            int loose = walletBalance(wallets, feature, WalletSource.PURCHASED)
                    + walletBalance(wallets, feature, WalletSource.ADMIN);
            balances.add(new FeatureBalance(feature, limit, used, remaining, trial, loose, remaining + trial + loose));
        }
        return new BillingSummaryResponse(info, balances);
    }

    @Transactional(readOnly = true)
    public PricingCatalogResponse getCatalog() {
        return new PricingCatalogResponse(
                planRepository.findByActiveTrueOrderBySortOrderAsc().stream().map(PlanResponse::from).toList(),
                creditPackRepository.findByActiveTrueOrderBySortOrderAsc().stream().map(CreditPackResponse::from).toList());
    }

    /**
     * Activates a plan for a user (called once a payment is confirmed or by an admin).
     * If the user already has an active, non-expired subscription, the new plan stacks on top of it:
     * both remaining quotas and the expiration date are extended.
     */
    @Transactional
    public Subscription activatePlan(Long userId, Plan plan) {
        LocalDateTime now = LocalDateTime.now();
        List<Subscription> valid = subscriptionRepository.findValidForUpdate(userId, SubscriptionStatus.ACTIVE, now);
        if (!valid.isEmpty()) {
            Subscription current = valid.get(0);
            LocalDateTime baseEnd = current.getEndAt().isAfter(now) ? current.getEndAt() : now;
            LocalDateTime newEnd = plan.getBillingCycle() == BillingCycle.YEARLY
                    ? baseEnd.plusYears(1) : baseEnd.plusMonths(1);

            current.setPlanId(plan.getId());
            current.setPlanCode(plan.getCode());
            current.setPlanName(plan.getName());
            current.setEndAt(newEnd);
            current.setLimitOcr(current.getLimitOcr() + plan.getOcrQuota());
            current.setLimitAi(current.getLimitAi() + plan.getAiQuota());
            current.setLimitExport(current.getLimitExport() + plan.getExportQuota());
            return subscriptionRepository.save(current);
        }

        LocalDateTime end = plan.getBillingCycle() == BillingCycle.YEARLY ? now.plusYears(1) : now.plusMonths(1);
        return subscriptionRepository.save(Subscription.builder()
                .userId(userId)
                .planId(plan.getId())
                .planCode(plan.getCode())
                .planName(plan.getName())
                .status(SubscriptionStatus.ACTIVE)
                .startAt(now)
                .endAt(end)
                .limitOcr(plan.getOcrQuota())
                .limitAi(plan.getAiQuota())
                .limitExport(plan.getExportQuota())
                .build());
    }

    private SubscriptionInfo toInfo(Subscription s) {
        return new SubscriptionInfo(s.getId(), s.getPlanCode(), s.getPlanName(), s.getStartAt(), s.getEndAt(),
                Boolean.TRUE.equals(s.getAutoRenew()));
    }

    private int walletBalance(List<CreditWallet> wallets, UsageFeature feature, WalletSource source) {
        return wallets.stream()
                .filter(w -> w.getFeature() == feature && w.getSource() == source)
                .mapToInt(CreditWallet::getBalance)
                .sum();
    }
}