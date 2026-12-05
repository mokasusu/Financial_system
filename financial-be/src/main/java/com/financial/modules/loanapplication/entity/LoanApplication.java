package com.financial.modules.loanapplication.entity;

import com.financial.modules.company.enums.CompanyType;
import com.financial.modules.industry.entity.IndustryGroup;
import com.financial.modules.loanapplication.enums.LoanWorkflowStatus;
import com.financial.modules.user.entity.User;
import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;

@Entity
@Table(
        name = "loan_applications",
        indexes = {
                @Index(name = "idx_la_created_by", columnList = "created_by_id"),
                @Index(name = "idx_la_tax_code", columnList = "tax_code"),
                @Index(name = "idx_la_industry_group", columnList = "industry_group_id"),
                @Index(name = "idx_la_app_code", columnList = "application_code", unique = true)
        }
)
@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class LoanApplication {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "application_code", nullable = false, unique = true, length = 50)
    private String applicationCode;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "created_by_id", nullable = false)
    private User createdBy;

    @ManyToOne(fetch = FetchType.EAGER)
    @JoinColumn(name = "industry_group_id", nullable = false)
    private IndustryGroup industryGroup;

    // --- 1. Thông tin chung về doanh nghiệp ---
    @Column(name = "company_name", nullable = false, length = 255)
    private String companyName;

    @Column(name = "tax_code", length = 30)
    private String taxCode;

    @Enumerated(EnumType.STRING)
    @Column(name = "company_type", length = 50)
    private CompanyType companyType;

    @Column(name = "business_detail", length = 500)
    private String businessDetail;

    @Column(name = "established_date")
    private LocalDate establishedDate;

    @Column(name = "legal_representative", length = 255)
    private String legalRepresentative;

    @Column(name = "address", length = 500)
    private String address;

    @Column(name = "phone", length = 30)
    private String phone;

    @Column(name = "email", length = 150)
    private String email;

    @Column(name = "website", length = 255)
    private String website;

    // --- 2. Thông tin đề nghị cấp tín dụng (Nullable -> Thiếu sẽ ghi "Chưa có dữ liệu") ---
    @Lob
    @Column(name = "loan_purpose", columnDefinition = "TEXT")
    private String loanPurpose;

    @Column(name = "requested_amount", precision = 24, scale = 2)
    private BigDecimal requestedAmount;

    @Column(name = "loan_term_months")
    private Integer loanTermMonths;

    @Column(name = "borrowing_method", length = 255)
    private String borrowingMethod;

    @Column(name = "repayment_method", length = 255)
    private String repaymentMethod;

    @Lob
    @Column(name = "collateral_info", columnDefinition = "TEXT")
    private String collateralInfo;

    @Lob
    @Column(name = "analyst_notes", columnDefinition = "TEXT")
    private String analystNotes;

    @Enumerated(EnumType.STRING)
    @Column(name = "workflow_status", nullable = false, length = 40)
    @Builder.Default
    private LoanWorkflowStatus workflowStatus = LoanWorkflowStatus.DRAFT;

    @Column(name = "deleted", nullable = false)
    @Builder.Default
    private Boolean deleted = false;

    @Column(name = "deleted_at")
    private LocalDateTime deletedAt;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    private LocalDateTime updatedAt;

    @PrePersist
    protected void onCreate() {
        if (workflowStatus == null) {
            workflowStatus = LoanWorkflowStatus.DRAFT;
        }
        if (deleted == null) {
            deleted = false;
        }
    }
}
