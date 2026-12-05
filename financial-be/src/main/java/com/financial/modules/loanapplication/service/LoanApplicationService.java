package com.financial.modules.loanapplication.service;

import com.financial.common.response.PageResponse;
import com.financial.modules.loanapplication.dto.LoanApplicationRequest;
import com.financial.modules.loanapplication.dto.LoanApplicationResponse;
import com.financial.modules.loanapplication.dto.TaxCodeLookupResponse;
import com.financial.modules.loanapplication.enums.LoanWorkflowStatus;
import org.springframework.data.domain.Pageable;

public interface LoanApplicationService {

    PageResponse<LoanApplicationResponse> getLoanApplications(
            Long userId,
            String keyword,
            Long industryGroupId,
            LoanWorkflowStatus status,
            Pageable pageable
    );

    LoanApplicationResponse getLoanApplicationById(Long userId, Long id);

    LoanApplicationResponse createLoanApplication(Long userId, LoanApplicationRequest request);

    LoanApplicationResponse updateLoanApplication(Long userId, Long id, LoanApplicationRequest request);

    void deleteLoanApplication(Long userId, Long id);

    TaxCodeLookupResponse lookupByTaxCode(Long userId, String taxCode);
}
