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
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class EntitlementServiceTest {

    private static final Long USER = 7L;

    private SubscriptionRepository subscriptionRepository;
    private CreditWalletRepository walletRepository;
    private UsageLogRepository usageLogRepository;
    private EntitlementService service;

    private CreditWallet trial;
    private CreditWallet purchased;

    @BeforeEach
    void setUp() {
        subscriptionRepository = mock(SubscriptionRepository.class);
        walletRepository = mock(CreditWalletRepository.class);
        usageLogRepository = mock(UsageLogRepository.class);
        service = new EntitlementService(subscriptionRepository, walletRepository, usageLogRepository, 3, 3, 0);

        trial = wallet(WalletSource.TRIAL, 3);
        purchased = wallet(WalletSource.PURCHASED, 0);

        when(walletRepository.findByUserIdAndFeatureAndSource(eq(USER), any(), eq(WalletSource.TRIAL)))
                .thenReturn(Optional.of(trial));
        when(walletRepository.findByUserIdAndFeatureAndSource(eq(USER), any(), eq(WalletSource.PURCHASED)))
                .thenReturn(Optional.of(purchased));
        when(walletRepository.findByUserIdAndFeatureAndSource(eq(USER), any(), eq(WalletSource.ADMIN)))
                .thenReturn(Optional.empty());
        when(walletRepository.save(any(CreditWallet.class))).thenAnswer(i -> i.getArgument(0));
        when(subscriptionRepository.save(any(Subscription.class))).thenAnswer(i -> i.getArgument(0));
        when(subscriptionRepository.findValidForUpdate(eq(USER), eq(SubscriptionStatus.ACTIVE), any()))
                .thenReturn(List.of());
        when(usageLogRepository.save(any(UsageLog.class))).thenAnswer(i -> {
            UsageLog l = i.getArgument(0);
            if (l.getId() == null) {
                l.setId(100L);
            }
            return l;
        });
        when(usageLogRepository.findTopByUserIdAndFeatureAndRefIdOrderByIdDesc(anyLong(), any(), anyLong()))
                .thenReturn(Optional.empty());
    }

    private CreditWallet wallet(WalletSource source, int balance) {
        return CreditWallet.builder().id((long) source.ordinal() + 1).userId(USER)
                .feature(UsageFeature.OCR).source(source).balance(balance).build();
    }

    private Subscription subscription(int limitOcr, int usedOcr) {
        return Subscription.builder().id(55L).userId(USER).planCode("PRO").planName("Pro")
                .status(SubscriptionStatus.ACTIVE)
                .startAt(LocalDateTime.now().minusDays(1)).endAt(LocalDateTime.now().plusDays(29))
                .limitOcr(limitOcr).usedOcr(usedOcr).build();
    }

    @Test
    void subscriptionQuotaIsConsumedBeforeTrialAndPurchased() {
        Subscription sub = subscription(2, 0);
        when(subscriptionRepository.findValidForUpdate(eq(USER), eq(SubscriptionStatus.ACTIVE), any()))
                .thenReturn(List.of(sub));
        purchased.setBalance(5);

        UsageLog log = service.reserve(USER, UsageFeature.OCR, 1L);

        assertEquals(UsageSource.SUBSCRIPTION, log.getSource());
        assertEquals(1, sub.getUsedOcr());
        assertEquals(3, trial.getBalance());
        assertEquals(5, purchased.getBalance());
    }

    @Test
    void trialIsConsumedBeforePurchasedWhenNoSubscription() {
        purchased.setBalance(5);

        UsageLog log = service.reserve(USER, UsageFeature.OCR, 1L);

        assertEquals(UsageSource.TRIAL, log.getSource());
        assertEquals(2, trial.getBalance());
        assertEquals(5, purchased.getBalance());
    }

    @Test
    void purchasedCreditsUsedAfterTrialIsExhausted() {
        trial.setBalance(0);
        purchased.setBalance(2);

        UsageLog log = service.reserve(USER, UsageFeature.OCR, 1L);

        assertEquals(UsageSource.PURCHASED, log.getSource());
        assertEquals(1, purchased.getBalance());
    }

    @Test
    void exhaustedSubscriptionFallsBackToTrial() {
        Subscription sub = subscription(2, 2);
        when(subscriptionRepository.findValidForUpdate(eq(USER), eq(SubscriptionStatus.ACTIVE), any()))
                .thenReturn(List.of(sub));

        UsageLog log = service.reserve(USER, UsageFeature.OCR, 1L);

        assertEquals(UsageSource.TRIAL, log.getSource());
        assertEquals(2, sub.getUsedOcr());
    }

    @Test
    void throwsQuotaExceededWhenNothingLeft() {
        trial.setBalance(0);

        QuotaExceededException ex = assertThrows(QuotaExceededException.class,
                () -> service.reserve(USER, UsageFeature.OCR, 1L));

        assertEquals("QUOTA_EXCEEDED", ex.getErrorCode());
        assertEquals(UsageFeature.OCR, ex.getFeature());
        Mockito.verify(usageLogRepository, Mockito.never()).save(any());
    }

    @Test
    void reserveIsIdempotentForSameReference() {
        UsageLog already = UsageLog.builder().id(9L).userId(USER).feature(UsageFeature.OCR).refId(1L)
                .source(UsageSource.TRIAL).status(UsageStatus.COMMITTED).build();
        when(usageLogRepository.findTopByUserIdAndFeatureAndRefIdOrderByIdDesc(USER, UsageFeature.OCR, 1L))
                .thenReturn(Optional.of(already));

        UsageLog log = service.reserve(USER, UsageFeature.OCR, 1L);

        assertSame(already, log);
        assertEquals(3, trial.getBalance());
    }

    @Test
    void refundedReferenceIsChargedAgain() {
        UsageLog refunded = UsageLog.builder().id(9L).userId(USER).feature(UsageFeature.OCR).refId(1L)
                .source(UsageSource.TRIAL).status(UsageStatus.REFUNDED).build();
        when(usageLogRepository.findTopByUserIdAndFeatureAndRefIdOrderByIdDesc(USER, UsageFeature.OCR, 1L))
                .thenReturn(Optional.of(refunded));

        UsageLog log = service.reserve(USER, UsageFeature.OCR, 1L);

        assertEquals(UsageStatus.RESERVED, log.getStatus());
        assertEquals(2, trial.getBalance());
    }

    @Test
    void refundReturnsCreditToTrialWalletAndIsIdempotent() {
        trial.setBalance(2);
        UsageLog usage = UsageLog.builder().id(9L).userId(USER).feature(UsageFeature.OCR).refId(1L)
                .source(UsageSource.TRIAL).status(UsageStatus.RESERVED).build();
        when(usageLogRepository.findTopByFeatureAndRefIdOrderByIdDesc(UsageFeature.OCR, 1L)).thenReturn(Optional.of(usage));
        when(usageLogRepository.findById(9L)).thenReturn(Optional.of(usage));

        service.refund(UsageFeature.OCR, 1L);
        service.refund(UsageFeature.OCR, 1L);

        assertEquals(3, trial.getBalance());
        assertEquals(UsageStatus.REFUNDED, usage.getStatus());
    }

    @Test
    void refundReturnsCreditToSubscription() {
        Subscription sub = subscription(2, 1);
        UsageLog usage = UsageLog.builder().id(9L).userId(USER).feature(UsageFeature.OCR).refId(1L)
                .source(UsageSource.SUBSCRIPTION).subscriptionId(55L).status(UsageStatus.RESERVED).build();
        when(usageLogRepository.findTopByFeatureAndRefIdOrderByIdDesc(UsageFeature.OCR, 1L)).thenReturn(Optional.of(usage));
        when(usageLogRepository.findById(9L)).thenReturn(Optional.of(usage));
        when(subscriptionRepository.findById(55L)).thenReturn(Optional.of(sub));

        service.refund(UsageFeature.OCR, 1L);

        assertEquals(0, sub.getUsedOcr());
    }

    @Test
    void assertAvailableThrowsWhenNoCredits() {
        trial.setBalance(0);
        when(subscriptionRepository.findValid(eq(USER), eq(SubscriptionStatus.ACTIVE), any())).thenReturn(List.of());
        when(walletRepository.findByUserId(USER)).thenReturn(List.of(trial, purchased));

        assertThrows(QuotaExceededException.class, () -> service.assertAvailable(USER, UsageFeature.OCR));
    }

    @Test
    void trialWalletsAreGrantedOnlyOncePerFeature() {
        service.ensureTrialWallets(USER);

        Mockito.verify(walletRepository).insertIfAbsent(USER, "OCR", "TRIAL", 3);
        Mockito.verify(walletRepository).insertIfAbsent(USER, "AI", "TRIAL", 3);
        Mockito.verify(walletRepository).insertIfAbsent(USER, "EXPORT", "TRIAL", 0);
        Mockito.verify(walletRepository, Mockito.times(3)).insertIfAbsent(anyLong(), anyString(), anyString(), anyInt());
    }
}