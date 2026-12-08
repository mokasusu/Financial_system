package com.financial.modules.billing.repository;

import com.financial.modules.billing.entity.CreditWallet;
import com.financial.modules.billing.enums.UsageFeature;
import com.financial.modules.billing.enums.WalletSource;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface CreditWalletRepository extends JpaRepository<CreditWallet, Long> {

    @Query(value = "SELECT * FROM credit_wallets WHERE user_id = :userId AND feature = :#{#feature.name()} "
            + "AND source = :#{#source.name()} FOR UPDATE", nativeQuery = true)
    Optional<CreditWallet> findByUserIdAndFeatureAndSource(@Param("userId") Long userId,
                                                           @Param("feature") UsageFeature feature,
                                                           @Param("source") WalletSource source);

    List<CreditWallet> findByUserId(Long userId);

    /** Creates the wallet only if absent (MySQL), so one-time grants such as the trial are never repeated. */
    @Modifying
    @Query(value = "INSERT IGNORE INTO credit_wallets (user_id, feature, source, balance, created_at, updated_at) "
            + "VALUES (:userId, :feature, :source, :balance, NOW(), NOW())", nativeQuery = true)
    int insertIfAbsent(@Param("userId") Long userId,
                       @Param("feature") String feature,
                       @Param("source") String source,
                       @Param("balance") int balance);
}
