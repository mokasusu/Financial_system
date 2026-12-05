package com.financial.modules.loanapplication.service;

import com.financial.modules.loanapplication.dto.CreditProposalReportResponse;

public interface CreditProposalReportService {

    CreditProposalReportResponse generateProposalReport(
            Long userId,
            Long loanApplicationId,
            Long preferredStatementId
    );
}
