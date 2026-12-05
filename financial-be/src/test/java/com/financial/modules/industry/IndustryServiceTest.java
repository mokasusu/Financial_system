package com.financial.modules.industry;

import com.financial.common.exception.InvalidIndustryThresholdException;
import com.financial.modules.financialindicator.entity.FinancialRatioDefinition;
import com.financial.modules.financialindicator.enums.EvaluationDirection;
import com.financial.modules.financialindicator.enums.FinancialRatioCategory;
import com.financial.modules.financialindicator.enums.FinancialUnit;
import com.financial.modules.financialindicator.repository.FinancialRatioDefinitionRepository;
import com.financial.modules.industry.dto.IndustryThresholdBulkUpdateRequest;
import com.financial.modules.industry.entity.IndustryGroup;
import com.financial.modules.industry.entity.IndustryThreshold;
import com.financial.modules.industry.repository.IndustryGroupRepository;
import com.financial.modules.industry.repository.IndustryThresholdRepository;
import com.financial.modules.industry.service.IndustryService;
import com.financial.modules.industry.service.impl.IndustryServiceImpl;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class IndustryServiceTest {

    @Mock
    private IndustryGroupRepository groupRepository;
    @Mock
    private IndustryThresholdRepository thresholdRepository;
    @Mock
    private FinancialRatioDefinitionRepository ratioRepository;

    private IndustryService industryService;

    @BeforeEach
    void setUp() {
        industryService = new IndustryServiceImpl(groupRepository, thresholdRepository, ratioRepository);
    }

    @Test
    @DisplayName("Evaluate HIGHER_IS_BETTER and LOWER_IS_BETTER industry thresholds accurately")
    void testEvaluateRatioBand() {
        IndustryGroup group = IndustryGroup.builder()
                .id(1L)
                .groupCode("MANUFACTURING")
                .groupName("Sản xuất công nghiệp")
                .build();

        IndustryThreshold crThreshold = IndustryThreshold.builder()
                .industryGroup(group)
                .direction(EvaluationDirection.HIGHER_IS_BETTER)
                .safeThreshold(new BigDecimal("1.50"))
                .warningThreshold(new BigDecimal("1.10"))
                .industryBenchmark(new BigDecimal("1.45"))
                .unit(FinancialUnit.TIMES)
                .build();

        assertThat(industryService.evaluateRatioBand("CURRENT_RATIO", new BigDecimal("1.65"), crThreshold).band())
                .isEqualTo("SAFE");
        assertThat(industryService.evaluateRatioBand("CURRENT_RATIO", new BigDecimal("1.25"), crThreshold).band())
                .isEqualTo("WARNING");
        assertThat(industryService.evaluateRatioBand("CURRENT_RATIO", new BigDecimal("0.85"), crThreshold).band())
                .isEqualTo("DANGER");

        // DEBT_RATIO stored as 0.58 decimal -> normalized to 58.00% against LOWER_IS_BETTER (safe=55, warning=68)
        IndustryThreshold debtRatioThreshold = IndustryThreshold.builder()
                .industryGroup(group)
                .direction(EvaluationDirection.LOWER_IS_BETTER)
                .safeThreshold(new BigDecimal("55.00"))
                .warningThreshold(new BigDecimal("68.00"))
                .industryBenchmark(new BigDecimal("55.00"))
                .unit(FinancialUnit.PERCENT)
                .build();

        IndustryService.RatioBandEvaluation eval = industryService.evaluateRatioBand(
                "DEBT_RATIO", new BigDecimal("0.58"), debtRatioThreshold
        );
        assertThat(eval.band()).isEqualTo("WARNING");
        assertThat(eval.normalizedValue()).isEqualByComparingTo("58.00");
    }

    @Test
    @DisplayName("Reject inverted safe/warning thresholds on bulk update")
    void testRejectInvertedThresholds() {
        IndustryGroup group = IndustryGroup.builder().id(1L).groupCode("MANUFACTURING").groupName("Sản xuất").build();
        FinancialRatioDefinition def = FinancialRatioDefinition.builder()
                .id(10L)
                .ratioCode("CURRENT_RATIO")
                .ratioName("Current Ratio")
                .category(FinancialRatioCategory.LIQUIDITY)
                .unit(FinancialUnit.TIMES)
                .evaluationDirection(EvaluationDirection.HIGHER_IS_BETTER)
                .build();
        IndustryThreshold existing = IndustryThreshold.builder()
                .id(100L)
                .industryGroup(group)
                .ratioDefinition(def)
                .direction(EvaluationDirection.HIGHER_IS_BETTER)
                .safeThreshold(new BigDecimal("1.50"))
                .warningThreshold(new BigDecimal("1.00"))
                .industryBenchmark(new BigDecimal("1.50"))
                .unit(FinancialUnit.TIMES)
                .build();

        when(groupRepository.findById(1L)).thenReturn(Optional.of(group));
        when(thresholdRepository.findByIndustryGroupIdOrderByIdAsc(1L)).thenReturn(List.of(existing));

        IndustryThresholdBulkUpdateRequest badReq = IndustryThresholdBulkUpdateRequest.builder()
                .thresholds(List.of(
                        IndustryThresholdBulkUpdateRequest.ThresholdItemUpdate.builder()
                                .ratioCode("CURRENT_RATIO")
                                .safeThreshold(new BigDecimal("0.80")) // invalid: < warning 1.20 for HIGHER_IS_BETTER
                                .warningThreshold(new BigDecimal("1.20"))
                                .industryBenchmark(new BigDecimal("1.50"))
                                .direction(EvaluationDirection.HIGHER_IS_BETTER)
                                .build()
                ))
                .build();

        assertThatThrownBy(() -> industryService.bulkUpdateThresholds(1L, badReq))
                .isInstanceOf(InvalidIndustryThresholdException.class);
    }
}
