package com.financial.modules.admin.service;

import com.financial.modules.admin.dto.AdjustCreditsRequest;
import com.financial.modules.billing.dto.BillingSummaryResponse;
import com.financial.modules.billing.entity.Plan;
import com.financial.modules.billing.entity.Subscription;
import com.financial.modules.billing.enums.BillingCycle;
import com.financial.modules.billing.enums.SubscriptionStatus;
import com.financial.modules.billing.enums.UsageFeature;
import com.financial.modules.billing.enums.WalletSource;
import com.financial.modules.billing.repository.PlanRepository;
import com.financial.modules.billing.repository.SubscriptionRepository;
import com.financial.modules.billing.repository.UsageLogRepository;
import com.financial.modules.billing.service.BillingService;
import com.financial.modules.billing.service.EntitlementService;
import com.financial.modules.user.entity.User;
import com.financial.modules.user.enums.UserRole;
import com.financial.modules.user.enums.UserStatus;
import com.financial.modules.user.repository.UserRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

class AdminUserServiceTest {

    private static final Long ADMIN_ID = 1L;
    private static final Long USER_ID = 2L;

    private UserRepository userRepository;
    private PlanRepository planRepository;
    private SubscriptionRepository subscriptionRepository;
    private BillingService billingService;
    private EntitlementService entitlementService;
    private AdminAuditService audit;
    private AdminUserService service;

    private User target;

    @BeforeEach
    void setUp() {
        userRepository = mock(UserRepository.class);
        planRepository = mock(PlanRepository.class);
        subscriptionRepository = mock(SubscriptionRepository.class);
        billingService = mock(BillingService.class);
        entitlementService = mock(EntitlementService.class);
        audit = mock(AdminAuditService.class);
        service = new AdminUserService(userRepository, planRepository, subscriptionRepository,
                mock(UsageLogRepository.class), billingService, entitlementService, audit);

        target = User.builder().id(USER_ID).email("u@x.com").fullName("U").role(UserRole.USER)
                .status(UserStatus.ACTIVE).build();
        when(userRepository.findById(USER_ID)).thenReturn(Optional.of(target));
        when(userRepository.findById(ADMIN_ID)).thenReturn(Optional.of(
                User.builder().id(ADMIN_ID).email("a@x.com").fullName("A").role(UserRole.ADMIN).build()));
        when(billingService.getSummary(any())).thenReturn(new BillingSummaryResponse(null, List.of()));
    }

    @Test
    void adminCannotDemoteSelf() {
        assertThrows(IllegalArgumentException.class, () -> service.updateRole(ADMIN_ID, ADMIN_ID, UserRole.USER));
        verify(userRepository, never()).save(any());
    }

    @Test
    void adminCannotLockSelf() {
        assertThrows(IllegalArgumentException.class, () -> service.updateStatus(ADMIN_ID, ADMIN_ID, UserStatus.LOCKED));
    }

    @Test
    void roleChangeIsPersistedAndAudited() {
        service.updateRole(ADMIN_ID, USER_ID, UserRole.ADMIN);

        assertEquals(UserRole.ADMIN, target.getRole());
        verify(audit).record(eq("USER_ROLE_CHANGE"), eq("USER"), eq(USER_ID), any());
    }

    @Test
    void lockingUserIsPersistedAndAudited() {
        service.updateStatus(ADMIN_ID, USER_ID, UserStatus.LOCKED);

        assertEquals(UserStatus.LOCKED, target.getStatus());
        verify(audit).record(eq("USER_STATUS_CHANGE"), eq("USER"), eq(USER_ID), any());
    }

    @Test
    void assigningPlanCancelsExistingAndActivatesNew() {
        Plan plan = Plan.builder().id(5L).code("PRO_MONTHLY").name("Pro").price(BigDecimal.TEN)
                .billingCycle(BillingCycle.MONTHLY).build();
        Subscription old = Subscription.builder().id(9L).userId(USER_ID).planCode("OLD").planName("Old")
                .status(SubscriptionStatus.ACTIVE).startAt(LocalDateTime.now().minusDays(2))
                .endAt(LocalDateTime.now().plusDays(10)).build();
        Subscription created = Subscription.builder().id(10L).endAt(LocalDateTime.now().plusMonths(1)).build();
        when(planRepository.findById(5L)).thenReturn(Optional.of(plan));
        when(subscriptionRepository.findByUserIdAndStatus(USER_ID, SubscriptionStatus.ACTIVE)).thenReturn(List.of(old));
        when(billingService.activatePlan(USER_ID, plan)).thenReturn(created);

        service.assignPlan(USER_ID, 5L);

        assertEquals(SubscriptionStatus.CANCELLED, old.getStatus());
        assertFalse(old.getEndAt().isAfter(LocalDateTime.now()));
        verify(billingService).activatePlan(USER_ID, plan);
        verify(audit).record(eq("USER_ASSIGN_PLAN"), eq("USER"), eq(USER_ID), any());
    }

    @Test
    void adjustingCreditsWithZeroQuantityIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> service.adjustCredits(USER_ID, new AdjustCreditsRequest(UsageFeature.OCR, 0, "x")));
    }

    @Test
    void adjustingCreditsGoesToAdminWalletAndIsAudited() {
        service.adjustCredits(USER_ID, new AdjustCreditsRequest(UsageFeature.AI, 5, "compensation"));

        verify(entitlementService).addCredits(USER_ID, UsageFeature.AI, WalletSource.ADMIN, 5);
        verify(audit).record(eq("USER_ADJUST_CREDITS"), eq("USER"), eq(USER_ID), any());
    }
}