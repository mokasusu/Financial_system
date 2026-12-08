package com.financial.modules.admin.service;

import com.financial.modules.admin.dto.AdminOrderResponse;
import com.financial.modules.admin.dto.AdminRevenueSummaryResponse;
import com.financial.modules.admin.dto.AdminRevenueSummaryResponse.DailyRevenuePoint;
import com.financial.modules.admin.dto.AdminRevenueSummaryResponse.FeatureUsageStat;
import com.financial.modules.admin.dto.AdminRevenueSummaryResponse.ItemRevenueBreakdown;
import com.financial.modules.admin.dto.AdminRevenueSummaryResponse.MonthlyRevenuePoint;
import com.financial.modules.admin.dto.AdminRevenueSummaryResponse.TopUserRevenue;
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
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

@Service
public class AdminRevenueService {

    private static final DateTimeFormatter DAY_FMT = DateTimeFormatter.ISO_LOCAL_DATE;
    private static final DateTimeFormatter MONTH_FMT = DateTimeFormatter.ofPattern("yyyy-MM");

    private final PaymentOrderRepository orderRepository;
    private final SubscriptionRepository subscriptionRepository;
    private final UsageLogRepository usageLogRepository;
    private final UserRepository userRepository;

    public AdminRevenueService(
            PaymentOrderRepository orderRepository,
            SubscriptionRepository subscriptionRepository,
            UsageLogRepository usageLogRepository,
            UserRepository userRepository) {
        this.orderRepository = orderRepository;
        this.subscriptionRepository = subscriptionRepository;
        this.usageLogRepository = usageLogRepository;
        this.userRepository = userRepository;
    }

    @Transactional(readOnly = true)
    public AdminRevenueSummaryResponse getSummary(String mockFilter, LocalDate fromDate, LocalDate toDate) {
        Boolean mock = parseMockFilter(mockFilter);
        LocalDateTime from = fromDate != null ? fromDate.atStartOfDay() : null;
        LocalDateTime to = toDate != null ? toDate.plusDays(1).atStartOfDay() : null;

        List<PaymentOrder> paid = orderRepository.findPaidForRevenue(PaymentOrderStatus.PAID, mock, from, to);

        BigDecimal totalRevenue = BigDecimal.ZERO;
        BigDecimal planRevenue = BigDecimal.ZERO;
        BigDecimal creditRevenue = BigDecimal.ZERO;

        Map<String, Agg> byDay = new TreeMap<>();
        Map<String, Agg> byMonth = new TreeMap<>();
        Map<String, ItemAgg> byItem = new LinkedHashMap<>();
        Map<Long, Agg> byUser = new HashMap<>();

        for (PaymentOrder o : paid) {
            BigDecimal amount = o.getAmount() == null ? BigDecimal.ZERO : o.getAmount();
            totalRevenue = totalRevenue.add(amount);
            if (o.getItemType() == OrderItemType.PLAN) {
                planRevenue = planRevenue.add(amount);
            } else {
                creditRevenue = creditRevenue.add(amount);
            }

            LocalDateTime ts = o.getPaidAt() != null ? o.getPaidAt() : o.getCreatedAt();
            if (ts != null) {
                byDay.computeIfAbsent(ts.format(DAY_FMT), k -> new Agg()).add(amount);
                byMonth.computeIfAbsent(ts.format(MONTH_FMT), k -> new Agg()).add(amount);
            }

            String itemKey = o.getItemType() + ":" + o.getItemCode();
            byItem.computeIfAbsent(itemKey, k -> new ItemAgg(o.getItemCode(), o.getItemName(), o.getItemType()))
                    .add(amount);

            byUser.computeIfAbsent(o.getUserId(), k -> new Agg()).add(amount);
        }

        List<DailyRevenuePoint> daily = byDay.entrySet().stream()
                .map(e -> new DailyRevenuePoint(e.getKey(), e.getValue().amount, e.getValue().count))
                .toList();

        List<MonthlyRevenuePoint> monthly = byMonth.entrySet().stream()
                .map(e -> new MonthlyRevenuePoint(e.getKey(), e.getValue().amount, e.getValue().count))
                .toList();

        List<ItemRevenueBreakdown> items = byItem.values().stream()
                .sorted(Comparator.comparing((ItemAgg a) -> a.amount).reversed())
                .map(a -> new ItemRevenueBreakdown(a.code, a.name, a.type, a.amount, a.count))
                .toList();

        Map<Long, User> userMap = loadUsers(byUser.keySet());
        List<TopUserRevenue> topUsers = byUser.entrySet().stream()
                .sorted(Comparator.comparing((Map.Entry<Long, Agg> e) -> e.getValue().amount).reversed())
                .limit(10)
                .map(e -> {
                    User u = userMap.get(e.getKey());
                    return new TopUserRevenue(
                            e.getKey(),
                            u != null ? u.getEmail() : "user#" + e.getKey(),
                            u != null ? u.getFullName() : "",
                            e.getValue().amount,
                            e.getValue().count);
                })
                .toList();

        long activeSubs = subscriptionRepository.countActive(SubscriptionStatus.ACTIVE, LocalDateTime.now());
        long totalUsers = userRepository.count();
        long payingUsers = byUser.size();
        double conversion = totalUsers > 0 ? Math.round((payingUsers * 10000.0) / totalUsers) / 100.0 : 0.0;

        Map<UsageFeature, Long> usageCounts = new EnumMap<>(UsageFeature.class);
        for (UsageFeature f : UsageFeature.values()) {
            usageCounts.put(f, 0L);
        }
        for (Object[] row : usageLogRepository.countActiveUsageByFeature()) {
            if (row[0] instanceof UsageFeature f && row[1] instanceof Number n) {
                usageCounts.put(f, n.longValue());
            }
        }
        List<FeatureUsageStat> usageStats = Arrays.stream(UsageFeature.values())
                .map(f -> new FeatureUsageStat(f, usageCounts.getOrDefault(f, 0L)))
                .toList();

        return new AdminRevenueSummaryResponse(
                totalRevenue, planRevenue, creditRevenue, paid.size(),
                activeSubs, totalUsers, payingUsers, conversion,
                daily, monthly, items, topUsers, usageStats);
    }

    @Transactional(readOnly = true)
    public Page<AdminOrderResponse> listOrders(PaymentOrderStatus status, String mockFilter, Pageable pageable) {
        Boolean mock = parseMockFilter(mockFilter);
        Page<PaymentOrder> page = orderRepository.findForAdmin(status, mock, pageable);
        Set<Long> userIds = page.getContent().stream().map(PaymentOrder::getUserId).collect(Collectors.toSet());
        Map<Long, User> users = loadUsers(userIds);
        return page.map(o -> {
            User u = users.get(o.getUserId());
            return AdminOrderResponse.from(o,
                    u != null ? u.getEmail() : "user#" + o.getUserId(),
                    u != null ? u.getFullName() : "");
        });
    }

    @Transactional(readOnly = true)
    public String exportOrdersCsv(PaymentOrderStatus status, String mockFilter) {
        Page<AdminOrderResponse> page = listOrders(status, mockFilter, PageRequest.of(0, 5000));
        StringBuilder sb = new StringBuilder();
        sb.append('\uFEFF'); // UTF-8 BOM for Excel
        sb.append("ID,TxnRef,UserEmail,UserName,ItemType,ItemCode,ItemName,Amount,Status,Provider,IsMock,PaidAt,CreatedAt\n");
        for (AdminOrderResponse o : page.getContent()) {
            sb.append(o.id()).append(',')
                    .append(csv(o.txnRef())).append(',')
                    .append(csv(o.userEmail())).append(',')
                    .append(csv(o.userFullName())).append(',')
                    .append(o.itemType()).append(',')
                    .append(csv(o.itemCode())).append(',')
                    .append(csv(o.itemName())).append(',')
                    .append(o.amount()).append(',')
                    .append(o.status()).append(',')
                    .append(csv(o.provider())).append(',')
                    .append(o.mock()).append(',')
                    .append(o.paidAt() != null ? o.paidAt() : "").append(',')
                    .append(o.createdAt() != null ? o.createdAt() : "").append('\n');
        }
        return sb.toString();
    }

    private Map<Long, User> loadUsers(Collection<Long> ids) {
        if (ids.isEmpty()) {
            return Collections.emptyMap();
        }
        return userRepository.findAllById(ids).stream()
                .collect(Collectors.toMap(User::getId, Function.identity()));
    }

    private static Boolean parseMockFilter(String mockFilter) {
        if (mockFilter == null || mockFilter.isBlank() || "ALL".equalsIgnoreCase(mockFilter)) {
            return null;
        }
        if ("MOCK".equalsIgnoreCase(mockFilter) || "true".equalsIgnoreCase(mockFilter)) {
            return Boolean.TRUE;
        }
        if ("REAL".equalsIgnoreCase(mockFilter) || "false".equalsIgnoreCase(mockFilter)) {
            return Boolean.FALSE;
        }
        return null;
    }

    private static String csv(String s) {
        if (s == null) return "";
        if (s.contains(",") || s.contains("\"") || s.contains("\n")) {
            return "\"" + s.replace("\"", "\"\"") + "\"";
        }
        return s;
    }

    private static final class Agg {
        BigDecimal amount = BigDecimal.ZERO;
        long count = 0;

        void add(BigDecimal v) {
            amount = amount.add(v);
            count++;
        }
    }

    private static final class ItemAgg {
        final String code;
        final String name;
        final OrderItemType type;
        BigDecimal amount = BigDecimal.ZERO;
        long count = 0;

        ItemAgg(String code, String name, OrderItemType type) {
            this.code = code;
            this.name = name;
            this.type = type;
        }

        void add(BigDecimal v) {
            amount = amount.add(v);
            count++;
        }
    }
}