package com.financial.modules.loanapplication;

import com.financial.modules.aianalysis.repository.AIAnalysisRepository;
import com.financial.modules.assessment.repository.AssessmentRepository;
import com.financial.modules.calculationengine.repository.FinancialCalculationRepository;
import com.financial.modules.financialstatement.entity.FinancialStatement;
import com.financial.modules.financialstatement.entity.FinancialStatementItem;
import com.financial.modules.financialstatement.enums.FinancialStatementStatus;
import com.financial.modules.financialstatement.enums.FinancialStatementType;
import com.financial.modules.financialstatement.enums.MappingStatus;
import com.financial.modules.financialstatement.repository.FinancialStatementItemRepository;
import com.financial.modules.financialstatement.repository.FinancialStatementRepository;
import com.financial.modules.industry.entity.IndustryGroup;
import com.financial.modules.industry.service.IndustryService;
import com.financial.modules.loanapplication.dto.CreditProposalReportResponse;
import com.financial.modules.loanapplication.entity.LoanApplication;
import com.financial.modules.loanapplication.enums.LoanWorkflowStatus;
import com.financial.modules.loanapplication.repository.LoanApplicationRepository;
import com.financial.modules.loanapplication.service.impl.CreditProposalReportServiceImpl;
import com.financial.modules.riskanalysis.repository.RiskAnalysisRepository;
import com.financial.modules.user.entity.User;
import com.financial.modules.user.repository.UserRepository;
import com.financial.modules.validation.repository.ValidationExecutionRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.math.BigDecimal;
import java.util.Collections;
import java.util.List;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CreditProposalReportServiceTest {

    @Mock
    private LoanApplicationRepository loanRepository;
    @Mock
    private FinancialStatementRepository statementRepository;
    @Mock
    private FinancialStatementItemRepository itemRepository;
    @Mock
    private FinancialCalculationRepository calculationRepository;
    @Mock
    private AssessmentRepository assessmentRepository;
    @Mock
    private ValidationExecutionRepository validationRepository;
    @Mock
    private RiskAnalysisRepository riskAnalysisRepository;
    @Mock
    private AIAnalysisRepository aiAnalysisRepository;
    @Mock
    private IndustryService industryService;
    @Mock
    private UserRepository userRepository;

    private CreditProposalReportServiceImpl reportService;

    @BeforeEach
    void setUp() {
        reportService = new CreditProposalReportServiceImpl(
                loanRepository,
                statementRepository,
                itemRepository,
                calculationRepository,
                assessmentRepository,
                validationRepository,
                riskAnalysisRepository,
                aiAnalysisRepository,
                industryService,
                userRepository
        );
    }

    @Test
    @DisplayName("Missing optional credit fields must strictly output 'Chưa có dữ liệu' without fabrication")
    void testMissingFieldsOutputExplicitChuaCoDuLieu() {
        User user = User.builder().id(1L).fullName("Nguyễn Chuyên Viên").build();
        IndustryGroup ig = IndustryGroup.builder().id(2L).groupCode("TRADING_RETAIL").groupName("Thương mại & Bán lẻ").build();
        LoanApplication loan = LoanApplication.builder()
                .id(10L)
                .applicationCode("HS-2026-TEST01")
                .createdBy(user)
                .industryGroup(ig)
                .companyName("Công ty TNHH Minh Quang")
                .taxCode(null)          // intentionally missing
                .loanPurpose(null)      // intentionally missing
                .requestedAmount(null)  // intentionally missing
                .borrowingMethod(null)  // intentionally missing
                .repaymentMethod(null)  // intentionally missing
                .workflowStatus(LoanWorkflowStatus.READY_FOR_PROPOSAL)
                .build();

        FinancialStatement stmt = FinancialStatement.builder()
                .id(50L)
                .loanApplication(loan)
                .fiscalYear(2025)
                .accountingStandard("TT200")
                .processingStatus(FinancialStatementStatus.DATA_CONFIRMED)
                .build();

        FinancialStatementItem bsItem = FinancialStatementItem.builder()
                .id(1L)
                .statementType(FinancialStatementType.BALANCE_SHEET)
                .code("270")
                .key("TOTAL_ASSETS")
                .label("Tổng cộng tài sản")
                .previousValue(new BigDecimal("10000000000"))
                .currentValue(new BigDecimal("12000000000"))
                .mappingStatus(MappingStatus.MATCHED)
                .build();

        when(loanRepository.findByIdAndCreatedByIdAndDeletedFalse(10L, 1L)).thenReturn(Optional.of(loan));
        when(statementRepository.findByLoanApplicationIdAndDeletedFalseOrderByFiscalYearDescCreatedAtDesc(10L))
                .thenReturn(List.of(stmt));
        when(itemRepository.findByFinancialStatementId(50L)).thenReturn(List.of(bsItem));
        when(industryService.getEffectiveThresholdMap(2L)).thenReturn(Collections.emptyMap());
        when(industryService.evaluateRatioBand(any(), any(), any())).thenReturn(
                new IndustryService.RatioBandEvaluation("INSUFFICIENT_DATA", "CHƯA ĐỦ DỮ LIỆU", null, "Chưa đủ dữ liệu")
        );
        when(userRepository.findById(1L)).thenReturn(Optional.of(user));

        CreditProposalReportResponse report = reportService.generateProposalReport(1L, 10L, 50L);

        assertThat(report.getGeneralCompanyInfo().getTaxCode()).isEqualTo("Chưa có dữ liệu");
        assertThat(report.getCreditRequestInfo().getLoanPurpose()).isEqualTo("Chưa có dữ liệu");
        assertThat(report.getCreditRequestInfo().getRequestedAmountDisplay()).isEqualTo("Chưa có dữ liệu");
        assertThat(report.getCreditRequestInfo().getBorrowingMethod()).isEqualTo("Chưa có dữ liệu");
        assertThat(report.getCreditRequestInfo().getRepaymentMethod()).isEqualTo("Chưa có dữ liệu");
        assertThat(report.getCreditProposal().getDecisionSupportDisclaimer()).contains("không tự động đưa ra quyết định phê duyệt hoặc từ chối");
        assertThat(report.getSignatureBlock().getPreparedByName()).isEqualTo("Nguyễn Chuyên Viên");
    }
}
