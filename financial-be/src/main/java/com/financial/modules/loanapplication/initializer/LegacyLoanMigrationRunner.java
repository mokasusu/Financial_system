package com.financial.modules.loanapplication.initializer;

import com.financial.modules.company.entity.Company;
import com.financial.modules.company.repository.CompanyRepository;
import com.financial.modules.financialstatement.entity.FinancialStatement;
import com.financial.modules.financialstatement.enums.FinancialStatementStatus;
import com.financial.modules.financialstatement.repository.FinancialStatementRepository;
import com.financial.modules.industry.entity.IndustryGroup;
import com.financial.modules.industry.initializer.IndustryPresetCatalog;
import com.financial.modules.industry.repository.IndustryGroupRepository;
import com.financial.modules.loanapplication.entity.LoanApplication;
import com.financial.modules.loanapplication.enums.LoanWorkflowStatus;
import com.financial.modules.loanapplication.repository.LoanApplicationRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

/**
 * Tự động chuyển đổi các hồ sơ Công ty và BCTC cũ (nếu có sẵn trong DB)
 * thành Hồ sơ Yêu cầu Vay vốn mặc định để bảo toàn lịch sử phân tích.
 */
@Slf4j
@Component
@Order(4)
@RequiredArgsConstructor
public class LegacyLoanMigrationRunner implements ApplicationRunner {

    private final CompanyRepository companyRepository;
    private final LoanApplicationRepository loanRepository;
    private final IndustryGroupRepository industryGroupRepository;
    private final FinancialStatementRepository statementRepository;

    @Override
    @Transactional
    public void run(ApplicationArguments args) {
        Optional<IndustryGroup> generalGroupOpt = industryGroupRepository
                .findByGroupCodeIgnoreCase(IndustryPresetCatalog.DEFAULT_GROUP_CODE);
        if (generalGroupOpt.isEmpty()) {
            return;
        }
        IndustryGroup generalGroup = generalGroupOpt.get();

        List<Company> companies = companyRepository.findAll();
        for (Company company : companies) {
            if (Boolean.TRUE.equals(company.getDeleted()) || company.getUser() == null) {
                continue;
            }
            Long userId = company.getUser().getId();
            if (loanRepository.existsByCreatedByIdAndDeletedFalse(userId)) {
                continue;
            }

            List<FinancialStatement> legacyStatements = statementRepository.findByCompanyIdAndDeletedFalse(company.getId());
            boolean hasConfirmed = legacyStatements.stream()
                    .anyMatch(s -> s.getProcessingStatus() == FinancialStatementStatus.DATA_CONFIRMED);

            LoanWorkflowStatus status = hasConfirmed
                    ? LoanWorkflowStatus.READY_FOR_PROPOSAL
                    : (!legacyStatements.isEmpty() ? LoanWorkflowStatus.ANALYZING : LoanWorkflowStatus.DRAFT);

            String fullAddress = String.join(", ",
                    java.util.stream.Stream.of(company.getAddress(), company.getWard(), company.getProvince())
                            .filter(s -> s != null && !s.isBlank())
                            .toList()
            );

            LoanApplication migrated = LoanApplication.builder()
                    .applicationCode("HS-" + LocalDate.now().getYear() + "-LEGACY" + company.getId())
                    .createdBy(company.getUser())
                    .industryGroup(generalGroup)
                    .companyName(company.getCompanyName())
                    .taxCode(company.getTaxCode())
                    .companyType(company.getCompanyType())
                    .businessDetail(company.getMainBusinessLine())
                    .establishedDate(company.getEstablishedDate())
                    .legalRepresentative(company.getLegalRepresentative())
                    .address(fullAddress.isBlank() ? null : fullAddress)
                    .phone(company.getPhone())
                    .email(company.getEmail())
                    .website(company.getWebsite())
                    .workflowStatus(status)
                    .deleted(false)
                    .build();

            LoanApplication savedLoan = loanRepository.save(migrated);

            for (FinancialStatement st : legacyStatements) {
                if (st.getLoanApplication() == null) {
                    st.setLoanApplication(savedLoan);
                    statementRepository.save(st);
                }
            }
            log.info("Migrated legacy company '{}' (ID={}) and {} statements into LoanApplication '{}'",
                    company.getCompanyName(), company.getId(), legacyStatements.size(), savedLoan.getApplicationCode());
        }
    }
}
