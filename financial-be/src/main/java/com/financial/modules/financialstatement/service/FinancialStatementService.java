package com.financial.modules.financialstatement.service;

import com.financial.common.response.PageResponse;
import com.financial.modules.financialstatement.dto.*;
import com.financial.modules.financialstatement.enums.FinancialStatementStatus;
import org.springframework.core.io.Resource;
import org.springframework.data.domain.Pageable;
import org.springframework.web.multipart.MultipartFile;

import java.util.List;

public interface FinancialStatementService {

    record StatementFileDownload(Resource resource, String filename, String contentType) {}

    StatementFileDownload getStatementFile(Long userId, Long statementId);

    FinancialStatementUploadResponse uploadFinancialStatement(
            Long userId,
            MultipartFile file,
            String period,
            Boolean enableAi,
            Boolean storeImages);

    default FinancialStatementUploadResponse uploadFinancialStatement(
            Long userId,
            Long loanApplicationId,
            MultipartFile file,
            String period,
            Boolean enableAi,
            Boolean storeImages) {
        return uploadFinancialStatement(userId, file, period, enableAi, storeImages);
    }

    /** Creates a statement without any file/OCR, pre-populated with the standard indicator template. */
    FinancialStatementUploadResponse createManualStatement(
            Long userId, Long loanApplicationId, String period, String accountingStandard);

    FinancialStatementStatusResponse triggerExtraction(Long userId, Long statementId);

    FinancialStatementStatusResponse getFinancialStatementStatus(Long userId, Long statementId);

    FinancialStatementResponse getFinancialStatement(Long userId, Long statementId);

    List<FinancialStatementItemResponse> getFinancialStatementItems(Long userId, Long statementId);

    List<FinancialStatementItemResponse> updateFinancialStatementItems(
            Long userId,
            Long statementId,
            FinancialStatementItemUpdateRequest request);

    List<FinancialStatementItemResponse> resetFinancialStatementItems(Long userId, Long statementId);

    default FinancialStatementResponse confirmFinancialData(Long userId, Long statementId) {
        return confirmFinancialData(userId, statementId, null);
    }

    FinancialStatementResponse confirmFinancialData(
            Long userId,
            Long statementId,
            FinancialStatementConfirmRequest request);

    FinancialStatementStatusResponse cancelProcessing(Long userId, Long statementId);

    PageResponse<FinancialStatementResponse> getFinancialStatements(
            Long userId,
            Integer fiscalYear,
            String period,
            FinancialStatementStatus status,
            Pageable pageable);

    default PageResponse<FinancialStatementResponse> getFinancialStatements(
            Long userId,
            Long loanApplicationId,
            Boolean includeDrafts,
            Integer fiscalYear,
            String period,
            FinancialStatementStatus status,
            Pageable pageable) {
        return getFinancialStatements(userId, fiscalYear, period, status, pageable);
    }

    void deleteFinancialStatement(Long userId, Long statementId);

    FinancialStatementResponse finalizeStatement(Long userId, Long statementId);

    void hardDeleteDraft(Long statementId);
}
