package com.financial.modules.billing.repository;

import com.financial.modules.billing.entity.UsageLog;
import com.financial.modules.billing.enums.UsageFeature;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Optional;

public interface UsageLogRepository extends JpaRepository<UsageLog, Long> {

    Optional<UsageLog> findTopByUserIdAndFeatureAndRefIdOrderByIdDesc(Long userId, UsageFeature feature, Long refId);

    Optional<UsageLog> findTopByFeatureAndRefIdOrderByIdDesc(UsageFeature feature, Long refId);

    java.util.List<UsageLog> findTop20ByUserIdOrderByIdDesc(Long userId);

    @org.springframework.data.jpa.repository.Query("select u.feature, count(u) from UsageLog u "
            + "where u.status <> com.financial.modules.billing.enums.UsageStatus.REFUNDED group by u.feature")
    java.util.List<Object[]> countActiveUsageByFeature();

    org.springframework.data.domain.Page<UsageLog> findByUserIdOrderByIdDesc(
            Long userId, org.springframework.data.domain.Pageable pageable);
}