package com.financial.modules.billing.repository;

import com.financial.modules.billing.entity.PaymentOrder;
import com.financial.modules.billing.enums.PaymentOrderStatus;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.time.LocalDateTime;
import java.util.Optional;

public interface PaymentOrderRepository extends JpaRepository<PaymentOrder, Long> {

    Optional<PaymentOrder> findByIdAndUserId(Long id, Long userId);

    Page<PaymentOrder> findByUserIdOrderByIdDesc(Long userId, Pageable pageable);

    @Query(value = "SELECT * FROM payment_orders WHERE txn_ref = :txnRef FOR UPDATE", nativeQuery = true)
    Optional<PaymentOrder> findByTxnRefForUpdate(@Param("txnRef") String txnRef);

    @Query("select o from PaymentOrder o where o.status = :status "
            + "and (:mock is null or o.mock = :mock) "
            + "and (:from is null or o.paidAt >= :from) "
            + "and (:to is null or o.paidAt < :to) "
            + "order by o.paidAt asc")
    java.util.List<PaymentOrder> findPaidForRevenue(
            @Param("status") PaymentOrderStatus status,
            @Param("mock") Boolean mock,
            @Param("from") LocalDateTime from,
            @Param("to") LocalDateTime to);

    @Query("select o from PaymentOrder o where "
            + "(:status is null or o.status = :status) "
            + "and (:mock is null or o.mock = :mock) "
            + "order by o.id desc")
    Page<PaymentOrder> findForAdmin(
            @Param("status") PaymentOrderStatus status,
            @Param("mock") Boolean mock,
            Pageable pageable);

    @Modifying
    @Query("update PaymentOrder o set o.status = :expired where o.status = :pending and o.expiresAt < :now")
    int expirePendingOrders(@Param("pending") PaymentOrderStatus pending,
                            @Param("expired") PaymentOrderStatus expired,
                            @Param("now") LocalDateTime now);
}
