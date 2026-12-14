package com.financial.modules.financialstatement.mapper;

import com.financial.modules.financialstatement.dto.FinancialStatementItemResponse;
import com.financial.modules.financialstatement.dto.FinancialStatementResponse;
import com.financial.modules.financialstatement.dto.FinancialStatementStatusResponse;
import com.financial.modules.financialstatement.entity.FinancialStatement;
import com.financial.modules.financialstatement.entity.FinancialStatementItem;
import com.financial.modules.financialstatement.entity.FinancialStatementItemDraft;
import org.springframework.stereotype.Component;

import java.math.BigDecimal;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

@Component
public class FinancialStatementMapper {

    private static final Pattern CODE_PATTERN = Pattern.compile("^\\s*0*(\\d+)([a-zA-Z]*)\\s*$");

    /**
     * Sắp xếp nhất quán các chỉ tiêu theo nhóm báo cáo (CĐKT -> KQKD -> LCTT)
     * và theo mã số tăng dần tự nhiên (01, 02, 10, ..., 100, 110, 111, ..., 411, 411a, 411b, ..., 440)
     * để các chỉ tiêu trong cùng một bảng luôn hiển thị liên tiếp nhau.
     */
    public static final Comparator<FinancialStatementItem> ITEM_DISPLAY_COMPARATOR = Comparator
            .comparingInt((FinancialStatementItem i) ->
                    i.getStatementType() != null ? i.getStatementType().ordinal() : Integer.MAX_VALUE)
            .thenComparingInt(i -> extractCodeNumber(i.getCode()))
            .thenComparing(i -> extractCodeSuffix(i.getCode()))
            .thenComparing(i -> i.getCode() != null ? i.getCode().trim().toLowerCase() : "")
            .thenComparing(i -> i.getId() != null ? i.getId() : Long.MAX_VALUE);

    private static int extractCodeNumber(String code) {
        if (code == null || code.isBlank()) return Integer.MAX_VALUE;
        Matcher m = CODE_PATTERN.matcher(code);
        if (m.matches()) {
            try {
                return Integer.parseInt(m.group(1));
            } catch (NumberFormatException ignored) {
                return Integer.MAX_VALUE;
            }
        }
        return Integer.MAX_VALUE;
    }

    private static String extractCodeSuffix(String code) {
        if (code == null || code.isBlank()) return "";
        Matcher m = CODE_PATTERN.matcher(code);
        return m.matches() ? m.group(2).toLowerCase() : "";
    }

    public FinancialStatementResponse toResponse(FinancialStatement statement) {
        if (statement == null) return null;

        List<FinancialStatementItemResponse> itemResponses = statement.getItems() != null
                ? statement.getItems().stream()
                        .sorted(ITEM_DISPLAY_COMPARATOR)
                        .map(this::toItemResponse)
                        .toList()
                : Collections.emptyList();

        String resolvedCompanyName = statement.getLoanApplication() != null
                ? statement.getLoanApplication().getCompanyName()
                : (statement.getCompany() != null ? statement.getCompany().getCompanyName() : null);

        return FinancialStatementResponse.builder()
                .id(statement.getId())
                .loanApplicationId(statement.getLoanApplication() != null ? statement.getLoanApplication().getId() : null)
                .loanApplicationCode(statement.getLoanApplication() != null ? statement.getLoanApplication().getApplicationCode() : null)
                .companyId(statement.getCompany() != null ? statement.getCompany().getId() : null)
                .companyName(resolvedCompanyName)
                .supabaseFileUrl(statement.getSupabaseFileUrl())
                .fileName(statement.getFileName())
                .fileSize(statement.getFileSize())
                .contentType(statement.getContentType())
                .accountingStandard(statement.getAccountingStandard())
                .fiscalYear(statement.getFiscalYear())
                .period(statement.getPeriod())
                .asOfDate(statement.getAsOfDate())
                .currentPeriodLabel(statement.getCurrentPeriodLabel())
                .previousPeriodLabel(statement.getPreviousPeriodLabel())
                .fileUrl(statement.getId() != null ? "/api/financial-statements/" + statement.getId() + "/file" : null)
                .unit(statement.getUnit())
                .processingStatus(statement.getProcessingStatus())
                .statusDisplayName(statement.getProcessingStatus() != null ? statement.getProcessingStatus().getDisplayName() : null)
                .ocrRequestId(statement.getOcrRequestId())
                .errorCode(statement.getErrorCode())
                .errorMessage(statement.getErrorMessage())
                .uploadedAt(statement.getUploadedAt())
                .processingStartedAt(statement.getProcessingStartedAt())
                .processingCompletedAt(statement.getProcessingCompletedAt())
                .createdAt(statement.getCreatedAt())
                .updatedAt(statement.getUpdatedAt())
                .isDraft(statement.getIsDraft())
                .items(itemResponses)
                .build();
    }

    public FinancialStatementStatusResponse toStatusResponse(FinancialStatement statement) {
        if (statement == null) return null;

        return FinancialStatementStatusResponse.builder()
                .id(statement.getId())
                .status(statement.getProcessingStatus())
                .statusDisplayName(statement.getProcessingStatus() != null ? statement.getProcessingStatus().getDisplayName() : null)
                .uploadedAt(statement.getUploadedAt())
                .processingStartedAt(statement.getProcessingStartedAt())
                .processingCompletedAt(statement.getProcessingCompletedAt())
                .errorCode(statement.getErrorCode())
                .errorMessage(statement.getErrorMessage())
                .build();
    }

    public FinancialStatementItemResponse toItemResponse(FinancialStatementItem item) {
        if (item == null) return null;

        FinancialStatementItemDraft draft = item.getDraft();

        BigDecimal activeCurrent = (draft != null && draft.getCurrentValue() != null)
                ? draft.getCurrentValue()
                : item.getCurrentValue();

        BigDecimal activePrevious = (draft != null && draft.getPreviousValue() != null)
                ? draft.getPreviousValue()
                : item.getPreviousValue();

        Boolean edited = draft != null ? draft.getEdited() : false;

        return FinancialStatementItemResponse.builder()
                .id(item.getId())
                .statementType(item.getStatementType())
                .statementTypeDisplayName(item.getStatementType() != null ? item.getStatementType().getDisplayName() : null)
                .accountingStandard(item.getAccountingStandard())
                .code(item.getCode())
                .key(item.getKey())
                .label(item.getLabel())
                .rawLabel(item.getRawLabel())
                .current(activeCurrent)
                .previous(activePrevious)
                .originalCurrentValue(item.getCurrentValue())
                .originalPreviousValue(item.getPreviousValue())
                .unit(item.getUnit())
                .sourcePage(item.getSourcePage())
                .confidence(item.getConfidence())
                .mappingStatus(item.getMappingStatus())
                .mappingStatusDisplayName(item.getMappingStatus() != null ? item.getMappingStatus().getDisplayName() : null)
                .edited(edited)
                .editedAt(draft != null ? draft.getEditedAt() : null)
                .build();
    }
}

