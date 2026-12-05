package com.financial.modules.loanapplication.dto;

import com.financial.modules.company.enums.CompanyType;
import com.financial.modules.financialstatement.dto.FinancialStatementResponse;
import com.financial.modules.loanapplication.enums.LoanWorkflowStatus;
import io.swagger.v3.oas.annotations.media.Schema;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@Schema(description = "Thông tin chi tiết Hồ sơ Yêu cầu Vay vốn và các kỳ BCTC trực thuộc")
public class LoanApplicationResponse {

    private Long id;
    private String applicationCode;

    // Nhóm ngành áp dụng ngưỡng
    private Long industryGroupId;
    private String industryGroupCode;
    private String industryGroupName;

    // Thông tin doanh nghiệp
    private String companyName;
    private String taxCode;
    private CompanyType companyType;
    private String businessDetail;
    private LocalDate establishedDate;
    private String legalRepresentative;
    private String address;
    private String phone;
    private String email;
    private String website;

    // Thông tin đề nghị cấp tín dụng
    private String loanPurpose;
    private BigDecimal requestedAmount;
    private Integer loanTermMonths;
    private String borrowingMethod;
    private String repaymentMethod;
    private String collateralInfo;
    private String analystNotes;

    // Tiến độ phân tích
    private LoanWorkflowStatus workflowStatus;
    private String workflowStatusDisplay;

    private long totalStatements;
    private long confirmedStatements;

    private LocalDateTime createdAt;
    private LocalDateTime updatedAt;

    private List<FinancialStatementResponse> statements;
}
