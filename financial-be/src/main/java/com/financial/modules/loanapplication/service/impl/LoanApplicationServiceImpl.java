package com.financial.modules.loanapplication.service.impl;

import com.financial.common.exception.IndustryGroupNotFoundException;
import com.financial.common.exception.LoanApplicationNotFoundException;
import com.financial.common.exception.UserNotFoundException;
import com.financial.common.response.PageResponse;
import com.financial.modules.financialstatement.dto.FinancialStatementResponse;
import com.financial.modules.financialstatement.entity.FinancialStatement;
import com.financial.modules.financialstatement.enums.FinancialStatementStatus;
import com.financial.modules.financialstatement.mapper.FinancialStatementMapper;
import com.financial.modules.financialstatement.repository.FinancialStatementRepository;
import com.financial.modules.industry.entity.IndustryGroup;
import com.financial.modules.industry.repository.IndustryGroupRepository;
import com.financial.modules.loanapplication.dto.LoanApplicationRequest;
import com.financial.modules.loanapplication.dto.LoanApplicationResponse;
import com.financial.modules.loanapplication.dto.TaxCodeLookupResponse;
import com.financial.modules.loanapplication.entity.LoanApplication;
import com.financial.modules.loanapplication.enums.LoanWorkflowStatus;
import com.financial.modules.loanapplication.repository.LoanApplicationRepository;
import com.financial.modules.loanapplication.service.LoanApplicationService;
import com.financial.modules.user.entity.User;
import com.financial.modules.user.repository.UserRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

@Slf4j
@Service
@RequiredArgsConstructor
public class LoanApplicationServiceImpl implements LoanApplicationService {

    private final LoanApplicationRepository loanRepository;
    private final IndustryGroupRepository industryGroupRepository;
    private final FinancialStatementRepository statementRepository;
    private final FinancialStatementMapper statementMapper;
    private final UserRepository userRepository;

    @Override
    @Transactional(readOnly = true)
    public PageResponse<LoanApplicationResponse> getLoanApplications(
            Long userId,
            String keyword,
            Long industryGroupId,
            LoanWorkflowStatus status,
            Pageable pageable
    ) {
        Page<LoanApplication> page = loanRepository.searchByUserWithFilters(
                userId,
                keyword != null ? keyword.trim() : null,
                industryGroupId,
                status,
                pageable
        );

        List<LoanApplicationResponse> items = page.getContent().stream()
                .map(app -> toResponse(app, false))
                .toList();

        return PageResponse.<LoanApplicationResponse>builder()
                .items(items)
                .pageNumber(page.getNumber())
                .pageSize(page.getSize())
                .totalElements(page.getTotalElements())
                .totalPages(page.getTotalPages())
                .isFirst(page.isFirst())
                .isLast(page.isLast())
                .build();
    }

    @Override
    @Transactional(readOnly = true)
    public LoanApplicationResponse getLoanApplicationById(Long userId, Long id) {
        LoanApplication app = loanRepository.findByIdAndCreatedByIdAndDeletedFalse(id, userId)
                .orElseThrow(() -> new LoanApplicationNotFoundException(id));
        return toResponse(app, true);
    }

    @Override
    @Transactional
    public LoanApplicationResponse createLoanApplication(Long userId, LoanApplicationRequest request) {
        User user = userRepository.findById(userId)
                .orElseThrow(() -> new UserNotFoundException("Không tìm thấy người dùng ID: " + userId));

        IndustryGroup industryGroup = industryGroupRepository.findById(request.getIndustryGroupId())
                .orElseThrow(() -> new IndustryGroupNotFoundException(request.getIndustryGroupId()));

        String appCode = generateApplicationCode();

        LoanApplication entity = LoanApplication.builder()
                .applicationCode(appCode)
                .createdBy(user)
                .industryGroup(industryGroup)
                .companyName(request.getCompanyName().trim())
                .taxCode(trimToNull(request.getTaxCode()))
                .companyType(request.getCompanyType())
                .businessDetail(trimToNull(request.getBusinessDetail()))
                .establishedDate(request.getEstablishedDate())
                .legalRepresentative(trimToNull(request.getLegalRepresentative()))
                .address(trimToNull(request.getAddress()))
                .phone(trimToNull(request.getPhone()))
                .email(trimToNull(request.getEmail()))
                .website(trimToNull(request.getWebsite()))
                .loanPurpose(trimToNull(request.getLoanPurpose()))
                .requestedAmount(request.getRequestedAmount())
                .loanTermMonths(request.getLoanTermMonths())
                .borrowingMethod(trimToNull(request.getBorrowingMethod()))
                .repaymentMethod(trimToNull(request.getRepaymentMethod()))
                .collateralInfo(trimToNull(request.getCollateralInfo()))
                .analystNotes(trimToNull(request.getAnalystNotes()))
                .workflowStatus(LoanWorkflowStatus.DRAFT)
                .deleted(false)
                .build();

        LoanApplication saved = loanRepository.save(entity);
        log.info("Created LoanApplication {} (ID={}) for user {}", saved.getApplicationCode(), saved.getId(), userId);
        return toResponse(saved, true);
    }

    @Override
    @Transactional
    public LoanApplicationResponse updateLoanApplication(Long userId, Long id, LoanApplicationRequest request) {
        LoanApplication app = loanRepository.findByIdAndCreatedByIdAndDeletedFalse(id, userId)
                .orElseThrow(() -> new LoanApplicationNotFoundException(id));

        IndustryGroup industryGroup = industryGroupRepository.findById(request.getIndustryGroupId())
                .orElseThrow(() -> new IndustryGroupNotFoundException(request.getIndustryGroupId()));

        app.setIndustryGroup(industryGroup);
        app.setCompanyName(request.getCompanyName().trim());
        app.setTaxCode(trimToNull(request.getTaxCode()));
        app.setCompanyType(request.getCompanyType());
        app.setBusinessDetail(trimToNull(request.getBusinessDetail()));
        app.setEstablishedDate(request.getEstablishedDate());
        app.setLegalRepresentative(trimToNull(request.getLegalRepresentative()));
        app.setAddress(trimToNull(request.getAddress()));
        app.setPhone(trimToNull(request.getPhone()));
        app.setEmail(trimToNull(request.getEmail()));
        app.setWebsite(trimToNull(request.getWebsite()));

        app.setLoanPurpose(trimToNull(request.getLoanPurpose()));
        app.setRequestedAmount(request.getRequestedAmount());
        app.setLoanTermMonths(request.getLoanTermMonths());
        app.setBorrowingMethod(trimToNull(request.getBorrowingMethod()));
        app.setRepaymentMethod(trimToNull(request.getRepaymentMethod()));
        app.setCollateralInfo(trimToNull(request.getCollateralInfo()));
        app.setAnalystNotes(trimToNull(request.getAnalystNotes()));

        LoanApplication updated = loanRepository.save(app);
        return toResponse(updated, true);
    }

    @Override
    @Transactional
    public void deleteLoanApplication(Long userId, Long id) {
        LoanApplication app = loanRepository.findByIdAndCreatedByIdAndDeletedFalse(id, userId)
                .orElseThrow(() -> new LoanApplicationNotFoundException(id));
        app.setDeleted(true);
        app.setDeletedAt(LocalDateTime.now());
        loanRepository.save(app);
        log.info("Soft-deleted LoanApplication ID={} for user {}", id, userId);
    }

    @Override
    @Transactional(readOnly = true)
    public TaxCodeLookupResponse lookupByTaxCode(Long userId, String taxCode) {
        String cleaned = trimToNull(taxCode);
        if (cleaned == null) {
            return TaxCodeLookupResponse.builder().found(false).build();
        }

        Optional<LoanApplication> opt = loanRepository
                .findTopByCreatedByIdAndTaxCodeIgnoreCaseAndDeletedFalseOrderByUpdatedAtDesc(userId, cleaned);

        if (opt.isEmpty()) {
            return TaxCodeLookupResponse.builder().found(false).taxCode(cleaned).build();
        }

        LoanApplication prev = opt.get();
        return TaxCodeLookupResponse.builder()
                .found(true)
                .taxCode(prev.getTaxCode())
                .companyName(prev.getCompanyName())
                .industryGroupId(prev.getIndustryGroup() != null ? prev.getIndustryGroup().getId() : null)
                .industryGroupName(prev.getIndustryGroup() != null ? prev.getIndustryGroup().getGroupName() : null)
                .companyType(prev.getCompanyType())
                .businessDetail(prev.getBusinessDetail())
                .establishedDate(prev.getEstablishedDate())
                .legalRepresentative(prev.getLegalRepresentative())
                .address(prev.getAddress())
                .phone(prev.getPhone())
                .email(prev.getEmail())
                .website(prev.getWebsite())
                .build();
    }

    private LoanApplicationResponse toResponse(LoanApplication app, boolean includeStatements) {
        long totalStmts = statementRepository.countByLoanApplicationIdAndDeletedFalse(app.getId());
        long confirmedStmts = statementRepository.countByLoanApplicationIdAndProcessingStatusAndDeletedFalse(
                app.getId(), FinancialStatementStatus.DATA_CONFIRMED
        );

        List<FinancialStatementResponse> stmtDtos = null;
        if (includeStatements) {
            List<FinancialStatement> stmts = statementRepository
                    .findByLoanApplicationIdAndDeletedFalseOrderByFiscalYearDescCreatedAtDesc(app.getId());
            stmtDtos = stmts.stream().map(statementMapper::toResponse).toList();
        }

        IndustryGroup ig = app.getIndustryGroup();
        return LoanApplicationResponse.builder()
                .id(app.getId())
                .applicationCode(app.getApplicationCode())
                .industryGroupId(ig != null ? ig.getId() : null)
                .industryGroupCode(ig != null ? ig.getGroupCode() : null)
                .industryGroupName(ig != null ? ig.getGroupName() : null)
                .companyName(app.getCompanyName())
                .taxCode(app.getTaxCode())
                .companyType(app.getCompanyType())
                .businessDetail(app.getBusinessDetail())
                .establishedDate(app.getEstablishedDate())
                .legalRepresentative(app.getLegalRepresentative())
                .address(app.getAddress())
                .phone(app.getPhone())
                .email(app.getEmail())
                .website(app.getWebsite())
                .loanPurpose(app.getLoanPurpose())
                .requestedAmount(app.getRequestedAmount())
                .loanTermMonths(app.getLoanTermMonths())
                .borrowingMethod(app.getBorrowingMethod())
                .repaymentMethod(app.getRepaymentMethod())
                .collateralInfo(app.getCollateralInfo())
                .analystNotes(app.getAnalystNotes())
                .workflowStatus(app.getWorkflowStatus())
                .workflowStatusDisplay(app.getWorkflowStatus() != null ? app.getWorkflowStatus().getDisplayName() : null)
                .totalStatements(totalStmts)
                .confirmedStatements(confirmedStmts)
                .createdAt(app.getCreatedAt())
                .updatedAt(app.getUpdatedAt())
                .statements(stmtDtos)
                .build();
    }

    private String generateApplicationCode() {
        int year = LocalDate.now().getYear();
        String randomSuffix = UUID.randomUUID().toString().replace("-", "").substring(0, 6).toUpperCase();
        return "HS-" + year + "-" + randomSuffix;
    }

    private String trimToNull(String val) {
        if (val == null) return null;
        String t = val.trim();
        return t.isEmpty() ? null : t;
    }
}
