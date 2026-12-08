package com.financial.modules.admin.service;

import com.financial.common.exception.UserNotFoundException;
import com.financial.modules.admin.dto.AdjustCreditsRequest;
import com.financial.modules.admin.dto.AdminUsageLogResponse;
import com.financial.modules.admin.dto.AdminUserDetailResponse;
import com.financial.modules.admin.dto.AdminUserResponse;
import com.financial.modules.billing.entity.Plan;
import com.financial.modules.billing.entity.Subscription;
import com.financial.modules.billing.enums.SubscriptionStatus;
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
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.util.List;

@Service
public class AdminUserService {

    private final UserRepository userRepository;
    private final PlanRepository planRepository;
    private final SubscriptionRepository subscriptionRepository;
    private final UsageLogRepository usageLogRepository;
    private final BillingService billingService;
    private final EntitlementService entitlementService;
    private final AdminAuditService audit;

    public AdminUserService(
            UserRepository userRepository,
            PlanRepository planRepository,
            SubscriptionRepository subscriptionRepository,
            UsageLogRepository usageLogRepository,
            BillingService billingService,
            EntitlementService entitlementService,
            AdminAuditService audit) {
        this.userRepository = userRepository;
        this.planRepository = planRepository;
        this.subscriptionRepository = subscriptionRepository;
        this.usageLogRepository = usageLogRepository;
        this.billingService = billingService;
        this.entitlementService = entitlementService;
        this.audit = audit;
    }

    @Transactional
    public Page<AdminUserResponse> list(String query, Pageable pageable) {
        String q = query == null ? "" : query.trim();
        return userRepository.search(q, pageable).map(this::toResponse);
    }

    @Transactional
    public AdminUserDetailResponse detail(Long userId) {
        User user = getUser(userId);
        List<AdminUsageLogResponse> usage = usageLogRepository.findTop20ByUserIdOrderByIdDesc(userId).stream()
                .map(AdminUsageLogResponse::from).toList();
        return new AdminUserDetailResponse(toResponse(user), usage);
    }

    @Transactional
    public AdminUserResponse updateRole(Long adminId, Long userId, UserRole role) {
        if (adminId != null && adminId.equals(userId) && role != UserRole.ADMIN) {
            throw new IllegalArgumentException("Không thể tự hạ quyền của chính mình");
        }
        User user = getUser(userId);
        UserRole before = user.getRole();
        user.setRole(role);
        userRepository.save(user);
        audit.record("USER_ROLE_CHANGE", "USER", userId, user.getEmail() + ": " + before + " -> " + role);
        return toResponse(user);
    }

    @Transactional
    public AdminUserResponse updateStatus(Long adminId, Long userId, UserStatus status) {
        if (adminId != null && adminId.equals(userId) && status != UserStatus.ACTIVE) {
            throw new IllegalArgumentException("Không thể tự khóa tài khoản của chính mình");
        }
        User user = getUser(userId);
        UserStatus before = user.getStatus();
        user.setStatus(status);
        userRepository.save(user);
        audit.record("USER_STATUS_CHANGE", "USER", userId, user.getEmail() + ": " + before + " -> " + status);
        return toResponse(user);
    }

    /** Replaces the user's current subscription (if any) with a fresh period of the given plan. */
    @Transactional
    public AdminUserResponse assignPlan(Long userId, Long planId) {
        User user = getUser(userId);
        Plan plan = planRepository.findById(planId)
                .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy gói cước ID: " + planId));
        cancelActive(userId);
        Subscription sub = billingService.activatePlan(userId, plan);
        audit.record("USER_ASSIGN_PLAN", "USER", userId,
                user.getEmail() + " -> " + plan.getCode() + " until " + sub.getEndAt());
        return toResponse(user);
    }

    @Transactional
    public AdminUserResponse cancelSubscription(Long userId) {
        User user = getUser(userId);
        int cancelled = cancelActive(userId);
        audit.record("USER_CANCEL_SUBSCRIPTION", "USER", userId, user.getEmail() + " cancelled=" + cancelled);
        return toResponse(user);
    }

    @Transactional
    public AdminUserResponse adjustCredits(Long userId, AdjustCreditsRequest req) {
        if (req.quantity() == 0) {
            throw new IllegalArgumentException("Số lượng điều chỉnh phải khác 0");
        }
        User user = getUser(userId);
        entitlementService.addCredits(userId, req.feature(), WalletSource.ADMIN, req.quantity());
        audit.record("USER_ADJUST_CREDITS", "USER", userId,
                user.getEmail() + " " + req.feature() + " " + (req.quantity() > 0 ? "+" : "") + req.quantity()
                        + " reason=" + req.reason());
        return toResponse(user);
    }

    private int cancelActive(Long userId) {
        List<Subscription> active = subscriptionRepository.findByUserIdAndStatus(userId, SubscriptionStatus.ACTIVE);
        LocalDateTime now = LocalDateTime.now();
        for (Subscription s : active) {
            s.setStatus(SubscriptionStatus.CANCELLED);
            if (s.getEndAt().isAfter(now)) {
                s.setEndAt(now);
            }
        }
        subscriptionRepository.saveAll(active);
        return active.size();
    }

    private AdminUserResponse toResponse(User user) {
        return AdminUserResponse.from(user, billingService.getSummary(user.getId()));
    }

    private User getUser(Long userId) {
        return userRepository.findById(userId)
                .orElseThrow(() -> new UserNotFoundException("User not found with ID: " + userId));
    }
}