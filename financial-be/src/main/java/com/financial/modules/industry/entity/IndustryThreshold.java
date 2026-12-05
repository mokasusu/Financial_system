package com.financial.modules.industry.entity;

import com.financial.modules.financialindicator.entity.FinancialRatioDefinition;
import com.financial.modules.financialindicator.enums.EvaluationDirection;
import com.financial.modules.financialindicator.enums.FinancialUnit;
import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Entity
@Table(
        name = "industry_thresholds",
        uniqueConstraints = {
                @UniqueConstraint(
                        name = "uk_it_group_ratio",
                        columnNames = {"industry_group_id", "ratio_definition_id"}
                )
        },
        indexes = {
                @Index(name = "idx_it_group_id", columnList = "industry_group_id"),
                @Index(name = "idx_it_ratio_id", columnList = "ratio_definition_id"),
                @Index(name = "idx_it_is_active", columnList = "is_active")
        }
)
@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class IndustryThreshold {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "industry_group_id", nullable = false)
    private IndustryGroup industryGroup;

    @ManyToOne(fetch = FetchType.EAGER)
    @JoinColumn(name = "ratio_definition_id", nullable = false)
    private FinancialRatioDefinition ratioDefinition;

    @Enumerated(EnumType.STRING)
    @Column(name = "direction", nullable = false, length = 50)
    private EvaluationDirection direction;

    @Column(name = "safe_threshold", nullable = false, precision = 19, scale = 4)
    private BigDecimal safeThreshold;

    @Column(name = "warning_threshold", nullable = false, precision = 19, scale = 4)
    private BigDecimal warningThreshold;

    @Column(name = "industry_benchmark", nullable = false, precision = 19, scale = 4)
    private BigDecimal industryBenchmark;

    @Enumerated(EnumType.STRING)
    @Column(name = "unit", nullable = false, length = 50)
    private FinancialUnit unit;

    @Column(name = "is_key_ratio", nullable = false)
    @Builder.Default
    private Boolean isKeyRatio = false;

    @Column(name = "is_active", nullable = false)
    @Builder.Default
    private Boolean isActive = true;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    private LocalDateTime updatedAt;

    @PrePersist
    protected void onCreate() {
        if (isActive == null) {
            isActive = true;
        }
        if (isKeyRatio == null) {
            isKeyRatio = false;
        }
    }
}
