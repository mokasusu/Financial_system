package com.financial.modules.billing.repository;

import com.financial.modules.billing.entity.Subscription;
import com.financial.modules.billing.enums.SubscriptionStatus;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.time.LocalDateTime;
import java.util.List;

public interface SubscriptionRepository extends JpaRepository<Subscription, Long> {

    /** Locks the user's currently valid subscription rows (plain FOR UPDATE for both MySQL & MariaDB). */
    @Query(value = "SELECT * FROM subscriptions WHERE user_id = :userId AND status = :#{#status.name()} "
            + "AND start_at <= :now AND end_at > :now ORDER BY end_at DESC FOR UPDATE", nativeQuery = true)
    List<Subscription> findValidForUpdate(@Param("userId") Long userId,
                                          @Param("status") SubscriptionStatus status,
                                          @Param("now") LocalDateTime now);

    List<Subscription> findByUserIdAndStatus(Long userId, SubscriptionStatus status);

    @Query("select count(s) from Subscription s where s.status = :status and s.endAt > :now")
    long countActive(@Param("status") SubscriptionStatus status, @Param("now") LocalDateTime now);

    @org.springframework.data.jpa.repository.Modifying
    @Query("update Subscription s set s.status = :expired where s.status = :active and s.endAt <= :now")
    int expireOverdue(@Param("active") SubscriptionStatus active,
                      @Param("expired") SubscriptionStatus expired,
                      @Param("now") LocalDateTime now);

    @Query("select s from Subscription s where s.userId = :userId and s.status = :status "
            + "and s.startAt <= :now and s.endAt > :now order by s.endAt desc")
    List<Subscription> findValid(@Param("userId") Long userId,
                                 @Param("status") SubscriptionStatus status,
                                 @Param("now") LocalDateTime now);
}
