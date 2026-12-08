package com.financial.modules.billing.service;

import com.financial.common.exception.QuotaExceededException;
import com.financial.modules.billing.entity.CreditWallet;
import com.financial.modules.billing.entity.Subscription;
import com.financial.modules.billing.entity.UsageLog;
import com.financial.modules.billing.enums.SubscriptionStatus;
import com.financial.modules.billing.enums.UsageFeature;
import com.financial.modules.billing.enums.UsageSource;
import com.financial.modules.billing.enums.UsageStatus;
import com.financial.modules.billing.enums.WalletSource;
import com.financial.modules.billing.repository.CreditWalletRepository;
import com.financial.modules.billing.repository.SubscriptionRepository;
import com.financial.modules.billing.repository.UsageLogRepository;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

/**
 * Central place that decides whether a user may consume a paid feature and records the consumption.
 *
 * <p>Deduction order: active subscription quota, then TRIAL credits, then PURCHASED credits, then ADMIN credits.
 * Unused subscription quota never rolls over (each period is its own {@link Subscription}); loose credits never expire.
 *
 * <p>Concurrency: the user's TRIAL wallet row for the feature acts as a per-(user, feature) mutex
 * (pessimistic lock), which also makes {@link #reserve} idempotent for the same reference ID.
 */
@Slf4j
@Service
public class EntitlementService {

    private static final List<WalletSource> WALLET_ORDER =
            List.of(WalletSource.TRIAL, WalletSource.PURCHASED, WalletSource.ADMIN);

    private final SubscriptionRepository subscriptionRepository;
    private final CreditWalletRepository walletRepository;
    private final UsageLogRepository usageLogRepository;
    private final int trialOcr;
    private final int trialAi;
    private final int trialExport;

    public EntitlementService(
            SubscriptionRepository subscriptionRepository,
            CreditWalletRepository walletRepository,
            UsageLogRepository usageLogRepository,
            @Value("${app.billing.trial.ocr:3}") int trialOcr,
            @Value("${app.billing.trial.ai:3}") int trialAi,
            @Value("${app.billing.trial.export:0}") int trialExport) {
        this.subscriptionRepository = subscriptionRepository;
        this.walletRepository = walletRepository;
        this.usageLogRepository = usageLogRepository;
        this.trialOcr = trialOcr;
        this.trialAi = trialAi;
        this.trialExport = trialExport;
    }

    /** Grants the one-time trial credits (no-op for wallets that already exist, even if exhausted). */
    @Transactional
    public void ensureTrialWallets(Long userId) {
        walletRepository.insertIfAbsent(userId, UsageFeature.OCR.name(), WalletSource.TRIAL.name(), trialOcr);
        walletRepository.insertIfAbsent(userId, UsageFeature.AI.name(), WalletSource.TRIAL.name(), trialAi);
        walletRepository.insertIfAbsent(userId, UsageFeature.EXPORT.name(), WalletSource.TRIAL.name(), trialExport);
    }

    /** Fast pre-check without consuming anything; throws {@link QuotaExceededException} if nothing is left. */
    @Transactional
    public void assertAvailable(Long userId, UsageFeature feature) {
        ensureTrialWallets(userId);
        LocalDateTime now = LocalDateTime.now();
        boolean subscriptionHasQuota = subscriptionRepository
                .findValid(userId, SubscriptionStatus.ACTIVE, now).stream()
                .anyMatch(s -> s.remainingFor(feature) > 0);
        if (subscriptionHasQuota) {
            return;
        }
        boolean walletHasCredits = walletRepository.findByUserId(userId).stream()
                .anyMatch(w -> w.getFeature() == feature && w.getBalance() > 0);
        if (!walletHasCredits) {
            throw exceeded(feature);
        }
    }

    /**
     * Consumes one credit for {@code feature} on business object {@code refId}.
     * Idempotent: if this reference is already charged (RESERVED/COMMITTED) nothing more is consumed.
     * A previously REFUNDED reference is charged again.
     */
    @Transactional
    public UsageLog reserve(Long userId, UsageFeature feature, Long refId) {
        ensureTrialWallets(userId);
        CreditWallet mutex = lockWallet(userId, feature, WalletSource.TRIAL);

        Optional<UsageLog> existing = usageLogRepository
                .findTopByUserIdAndFeatureAndRefIdOrderByIdDesc(userId, feature, refId);
        if (existing.isPresent() && existing.get().getStatus() != UsageStatus.REFUNDED) {
            return existing.get();
        }

        UsageSource source;
        Long subscriptionId = null;

        Subscription subscription = subscriptionRepository
                .findValidForUpdate(userId, SubscriptionStatus.ACTIVE, LocalDateTime.now()).stream()
                .filter(s -> s.remainingFor(feature) > 0)
                .findFirst()
                .orElse(null);

        if (subscription != null) {
            subscription.adjustUsed(feature, 1);
            subscriptionRepository.save(subscription);
            source = UsageSource.SUBSCRIPTION;
            subscriptionId = subscription.getId();
        } else {
            source = null;
            for (WalletSource walletSource : WALLET_ORDER) {
                CreditWallet wallet = walletSource == WalletSource.TRIAL
                        ? mutex
                        : walletRepository.findByUserIdAndFeatureAndSource(userId, feature, walletSource).orElse(null);
                if (wallet != null && wallet.getBalance() > 0) {
                    wallet.setBalance(wallet.getBalance() - 1);
                    walletRepository.save(wallet);
                    source = UsageSource.valueOf(walletSource.name());
                    break;
                }
            }
            if (source == null) {
                throw exceeded(feature);
            }
        }

        UsageLog entry = existing.orElseGet(() -> UsageLog.builder()
                .userId(userId)
                .feature(feature)
                .refId(refId)
                .build());
        entry.setSource(source);
        entry.setSubscriptionId(subscriptionId);
        entry.setStatus(UsageStatus.RESERVED);
        UsageLog saved = usageLogRepository.save(entry);
        log.info("Reserved {} credit for user {} ref {} from {}", feature, userId, refId, source);
        return saved;
    }

    /** Marks a reserved credit as definitively consumed (feature delivered successfully). */
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void commit(UsageFeature feature, Long refId) {
        usageLogRepository.findTopByFeatureAndRefIdOrderByIdDesc(feature, refId)
                .filter(l -> l.getStatus() == UsageStatus.RESERVED)
                .ifPresent(l -> {
                    l.setStatus(UsageStatus.COMMITTED);
                    usageLogRepository.save(l);
                });
    }

    /** Gives the credit back to where it came from (feature failed). Safe to call more than once. */
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void refund(UsageFeature feature, Long refId) {
        Optional<UsageLog> found = usageLogRepository.findTopByFeatureAndRefIdOrderByIdDesc(feature, refId);
        if (found.isEmpty()) {
            return;
        }
        Long userId = found.get().getUserId();
        lockWallet(userId, feature, WalletSource.TRIAL);

        UsageLog usage = usageLogRepository.findById(found.get().getId()).orElse(null);
        if (usage == null || usage.getStatus() == UsageStatus.REFUNDED) {
            return;
        }

        if (usage.getSource() == UsageSource.SUBSCRIPTION) {
            if (usage.getSubscriptionId() != null) {
                subscriptionRepository.findById(usage.getSubscriptionId()).ifPresent(s -> {
                    s.adjustUsed(feature, -1);
                    subscriptionRepository.save(s);
                });
            }
        } else {
            WalletSource walletSource = WalletSource.valueOf(usage.getSource().name());
            walletRepository.findByUserIdAndFeatureAndSource(userId, feature, walletSource).ifPresent(w -> {
                w.setBalance(w.getBalance() + 1);
                walletRepository.save(w);
            });
        }
        usage.setStatus(UsageStatus.REFUNDED);
        usageLogRepository.save(usage);
        log.info("Refunded {} credit for user {} ref {}", feature, userId, refId);
    }

    /** Refund that never throws, for use inside failure handlers. */
    public void refundQuietly(UsageFeature feature, Long refId) {
        try {
            refund(feature, refId);
        } catch (Exception ex) {
            log.error("Failed to refund {} credit for ref {}: {}", feature, refId, ex.getMessage(), ex);
        }
    }

    /** Commit that never throws, for use inside success handlers. */
    public void commitQuietly(UsageFeature feature, Long refId) {
        try {
            commit(feature, refId);
        } catch (Exception ex) {
            log.error("Failed to commit {} credit for ref {}: {}", feature, refId, ex.getMessage(), ex);
        }
    }

    /** Adds loose credits to a wallet (purchase, admin adjustment). */
    @Transactional
    public CreditWallet addCredits(Long userId, UsageFeature feature, WalletSource source, int quantity) {
        walletRepository.insertIfAbsent(userId, feature.name(), source.name(), 0);
        CreditWallet wallet = lockWallet(userId, feature, source);
        wallet.setBalance(Math.max(0, wallet.getBalance() + quantity));
        return walletRepository.save(wallet);
    }

    private CreditWallet lockWallet(Long userId, UsageFeature feature, WalletSource source) {
        return walletRepository.findByUserIdAndFeatureAndSource(userId, feature, source)
                .orElseThrow(() -> new IllegalStateException(
                        "Wallet missing for user " + userId + " " + feature + " " + source));
    }

    private QuotaExceededException exceeded(UsageFeature feature) {
        String label = switch (feature) {
            case OCR -> "OCR";
            case AI -> "phân tích AI";
            case EXPORT -> "xuất tờ trình";
        };
        return new QuotaExceededException(feature,
                "Bạn đã hết lượt " + label + ". Vui lòng nâng cấp gói hoặc mua thêm lượt lẻ.");
    }
}