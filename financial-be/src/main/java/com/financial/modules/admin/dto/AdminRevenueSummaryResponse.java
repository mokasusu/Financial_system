package com.financial.modules.admin.dto;

import com.financial.modules.billing.enums.OrderItemType;
import com.financial.modules.billing.enums.UsageFeature;

import java.math.BigDecimal;
import java.util.List;

public record AdminRevenueSummaryResponse(
        BigDecimal totalRevenue,
        BigDecimal planRevenue,
        BigDecimal creditRevenue,
        long paidOrdersCount,
        long activeSubscriptionsCount,
        long totalUsersCount,
        long payingUsersCount,
        double conversionRatePercent,
        List<DailyRevenuePoint> dailyRevenue,
        List<MonthlyRevenuePoint> monthlyRevenue,
        List<ItemRevenueBreakdown> byItem,
        List<TopUserRevenue> topUsers,
        List<FeatureUsageStat> usageByFeature) {

    public record DailyRevenuePoint(String date, BigDecimal revenue, long orders) {
    }

    public record MonthlyRevenuePoint(String month, BigDecimal revenue, long orders) {
    }

    public record ItemRevenueBreakdown(
            String itemCode,
            String itemName,
            OrderItemType itemType,
            BigDecimal revenue,
            long orders) {
    }

    public record TopUserRevenue(
            Long userId,
            String email,
            String fullName,
            BigDecimal totalSpent,
            long orders) {
    }

    public record FeatureUsageStat(UsageFeature feature, long count) {
    }
}