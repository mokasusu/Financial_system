package com.financial.modules.billing.entity;

import com.financial.modules.billing.enums.SubscriptionStatus;
import com.financial.modules.billing.enums.UsageFeature;
import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import java.time.LocalDateTime;

/**
 * A user's purchased plan period. Quotas are snapshotted from the plan at activation so later plan edits
 * never affect running subscriptions. Unused quota does not roll over: every new period is a new row.
 */
@Entity
@Table(name = "subscriptions", indexes = {
        @Index(name = "idx_sub_user_status", columnList = "user_id, status, end_at")
})
@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class Subscription {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "user_id", nullable = false)
    private Long userId;

    @Column(name = "plan_id")
    private Long planId;

    @Column(name = "plan_code", nullable = false, length = 50)
    private String planCode;

    @Column(name = "plan_name", nullable = false)
    private String planName;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    @Builder.Default
    private SubscriptionStatus status = SubscriptionStatus.ACTIVE;

    @Column(name = "start_at", nullable = false)
    private LocalDateTime startAt;

    @Column(name = "end_at", nullable = false)
    private LocalDateTime endAt;

    @Column(name = "auto_renew", nullable = false)
    @Builder.Default
    private Boolean autoRenew = false;

    @Column(name = "limit_ocr", nullable = false)
    @Builder.Default
    private Integer limitOcr = 0;

    @Column(name = "limit_ai", nullable = false)
    @Builder.Default
    private Integer limitAi = 0;

    @Column(name = "limit_export", nullable = false)
    @Builder.Default
    private Integer limitExport = 0;

    @Column(name = "used_ocr", nullable = false)
    @Builder.Default
    private Integer usedOcr = 0;

    @Column(name = "used_ai", nullable = false)
    @Builder.Default
    private Integer usedAi = 0;

    @Column(name = "used_export", nullable = false)
    @Builder.Default
    private Integer usedExport = 0;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    private LocalDateTime updatedAt;

    public int limitFor(UsageFeature feature) {
        return switch (feature) {
            case OCR -> limitOcr;
            case AI -> limitAi;
            case EXPORT -> limitExport;
        };
    }

    public int usedFor(UsageFeature feature) {
        return switch (feature) {
            case OCR -> usedOcr;
            case AI -> usedAi;
            case EXPORT -> usedExport;
        };
    }

    public int remainingFor(UsageFeature feature) {
        return Math.max(0, limitFor(feature) - usedFor(feature));
    }

    public void adjustUsed(UsageFeature feature, int delta) {
        switch (feature) {
            case OCR -> usedOcr = Math.max(0, usedOcr + delta);
            case AI -> usedAi = Math.max(0, usedAi + delta);
            case EXPORT -> usedExport = Math.max(0, usedExport + delta);
        }
    }
}