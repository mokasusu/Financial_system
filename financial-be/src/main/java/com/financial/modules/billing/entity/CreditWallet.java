package com.financial.modules.billing.entity;

import com.financial.modules.billing.enums.UsageFeature;
import com.financial.modules.billing.enums.WalletSource;
import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import java.time.LocalDateTime;

/** Non-expiring balance of loose credits (trial grants, purchased packs, admin adjustments). */
@Entity
@Table(name = "credit_wallets", uniqueConstraints = {
        @UniqueConstraint(name = "uk_wallet_user_feature_source", columnNames = {"user_id", "feature", "source"})
})
@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class CreditWallet {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "user_id", nullable = false)
    private Long userId;

    @Enumerated(EnumType.STRING)
    @Column(name = "feature", nullable = false, length = 20)
    private UsageFeature feature;

    @Enumerated(EnumType.STRING)
    @Column(name = "source", nullable = false, length = 20)
    private WalletSource source;

    @Column(name = "balance", nullable = false)
    @Builder.Default
    private Integer balance = 0;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    private LocalDateTime updatedAt;
}