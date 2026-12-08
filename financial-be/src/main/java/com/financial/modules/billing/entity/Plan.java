package com.financial.modules.billing.entity;

import com.financial.modules.billing.enums.BillingCycle;
import com.financial.modules.billing.enums.UsageFeature;
import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Entity
@Table(name = "plans", uniqueConstraints = @UniqueConstraint(name = "uk_plans_code", columnNames = "code"))
@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class Plan {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "code", nullable = false, length = 50)
    private String code;

    @Column(name = "name", nullable = false)
    private String name;

    @Column(name = "description", length = 1000)
    private String description;

    @Column(name = "price", nullable = false, precision = 18, scale = 0)
    private BigDecimal price;

    @Enumerated(EnumType.STRING)
    @Column(name = "billing_cycle", nullable = false, length = 20)
    private BillingCycle billingCycle;

    /** Quota per billing period (a YEARLY plan grants its quota for the whole year). */
    @Column(name = "ocr_quota", nullable = false)
    @Builder.Default
    private Integer ocrQuota = 0;

    @Column(name = "ai_quota", nullable = false)
    @Builder.Default
    private Integer aiQuota = 0;

    @Column(name = "export_quota", nullable = false)
    @Builder.Default
    private Integer exportQuota = 0;

    @Column(name = "active", nullable = false)
    @Builder.Default
    private Boolean active = true;

    @Column(name = "sort_order", nullable = false)
    @Builder.Default
    private Integer sortOrder = 0;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    private LocalDateTime updatedAt;

    public int quotaFor(UsageFeature feature) {
        return switch (feature) {
            case OCR -> ocrQuota == null ? 0 : ocrQuota;
            case AI -> aiQuota == null ? 0 : aiQuota;
            case EXPORT -> exportQuota == null ? 0 : exportQuota;
        };
    }
}