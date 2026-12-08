package com.financial.modules.billing.entity;

import com.financial.modules.billing.enums.UsageFeature;
import com.financial.modules.billing.enums.UsageSource;
import com.financial.modules.billing.enums.UsageStatus;
import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import java.time.LocalDateTime;

/** Ledger entry: one consumed (or refunded) credit for a given feature on a given business object. */
@Entity
@Table(name = "usage_logs", indexes = {
        @Index(name = "idx_usage_user_feature_ref", columnList = "user_id, feature, ref_id"),
        @Index(name = "idx_usage_feature_ref", columnList = "feature, ref_id"),
        @Index(name = "idx_usage_created", columnList = "created_at")
})
@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class UsageLog {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "user_id", nullable = false)
    private Long userId;

    @Enumerated(EnumType.STRING)
    @Column(name = "feature", nullable = false, length = 20)
    private UsageFeature feature;

    /** Statement ID (OCR), AI analysis ID (AI) or loan application ID (EXPORT). */
    @Column(name = "ref_id", nullable = false)
    private Long refId;

    @Enumerated(EnumType.STRING)
    @Column(name = "source", nullable = false, length = 20)
    private UsageSource source;

    @Column(name = "subscription_id")
    private Long subscriptionId;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private UsageStatus status;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    private LocalDateTime updatedAt;
}