package com.financial.modules.assessment.service.impl;

import com.financial.modules.assessment.dto.ScoringResult;
import com.financial.modules.assessment.entity.AssessmentCategoryScore;
import com.financial.modules.assessment.entity.AssessmentDetail;
import com.financial.modules.assessment.entity.ScoringConfiguration;
import com.financial.modules.assessment.enums.AssessmentScoringStatus;
import com.financial.modules.assessment.enums.HealthClassification;
import com.financial.modules.assessment.repository.ScoringConfigurationRepository;
import com.financial.modules.assessment.service.AssessmentScoringService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;
import java.util.Optional;
import java.util.Set;

@Slf4j
@Service
@RequiredArgsConstructor
public class AssessmentScoringServiceImpl implements AssessmentScoringService {

    private static final Set<String> CORE_KPI_CODES = Set.of("CURRENT_RATIO", "DEBT_TO_EQUITY", "ROA", "ROE");

    private final ScoringConfigurationRepository scoringConfigRepository;

    @Override
    public ScoringResult evaluateScoring(List<AssessmentDetail> details, List<AssessmentCategoryScore> categoryScores) {
        log.info("Evaluating assessment scoring...");

        // If industry band evaluation was computed on details, calculate weighted BigDecimal score (0-100)
        if (details != null && !details.isEmpty()) {
            boolean hasIndustryBands = details.stream()
                    .anyMatch(d -> d.getBandStatusSnapshot() != null);

            if (hasIndustryBands) {
                return computeIndustryWeightedScore(details);
            }
        }

        Optional<ScoringConfiguration> activeConfigOpt = scoringConfigRepository.findFirstByIsActiveTrueAndIsApprovedTrue();

        if (activeConfigOpt.isEmpty()) {
            log.info("No approved active scoring configuration found. Returning scoringStatus: NOT_CONFIGURED.");
            return ScoringResult.notConfigured();
        }

        ScoringConfiguration config = activeConfigOpt.get();

        if (config.getRatioWeightsJson() == null || config.getCategoryWeightsJson() == null
                || config.getClassificationRulesJson() == null) {
            log.warn("Scoring configuration '{}' is incomplete. Returning scoringStatus: PARTIAL.", config.getConfigName());
            return ScoringResult.partial(String.format("Cấu hình '%s' thiếu trọng số hoặc thang phân loại.", config.getConfigName()));
        }

        return ScoringResult.partial("Cấu hình trọng số đang chờ phê duyệt chi tiết.");
    }

    private ScoringResult computeIndustryWeightedScore(List<AssessmentDetail> details) {
        BigDecimal weightedSum = BigDecimal.ZERO;
        BigDecimal totalWeight = BigDecimal.ZERO;
        String industryName = null;

        for (AssessmentDetail d : details) {
            String band = d.getBandStatusSnapshot();
            if (band == null || "INSUFFICIENT_DATA".equalsIgnoreCase(band)) {
                continue;
            }
            if (industryName == null && d.getIndustryGroupNameSnapshot() != null) {
                industryName = d.getIndustryGroupNameSnapshot();
            }

            BigDecimal weight = (d.getRatioCodeSnapshot() != null
                    && CORE_KPI_CODES.contains(d.getRatioCodeSnapshot().toUpperCase()))
                    ? new BigDecimal("1.50")
                    : BigDecimal.ONE;

            BigDecimal itemScore = switch (band.toUpperCase()) {
                case "SAFE" -> new BigDecimal("100.00");
                case "WARNING" -> new BigDecimal("60.00");
                default -> new BigDecimal("20.00");
            };

            weightedSum = weightedSum.add(itemScore.multiply(weight));
            totalWeight = totalWeight.add(weight);
        }

        if (totalWeight.compareTo(BigDecimal.ZERO) == 0) {
            return ScoringResult.insufficientData();
        }

        BigDecimal overallScore = weightedSum.divide(totalWeight, 2, RoundingMode.HALF_UP);
        HealthClassification classification;
        if (overallScore.compareTo(new BigDecimal("85.00")) >= 0) {
            classification = HealthClassification.EXCELLENT;
        } else if (overallScore.compareTo(new BigDecimal("70.00")) >= 0) {
            classification = HealthClassification.GOOD;
        } else if (overallScore.compareTo(new BigDecimal("50.00")) >= 0) {
            classification = HealthClassification.AVERAGE;
        } else if (overallScore.compareTo(new BigDecimal("35.00")) >= 0) {
            classification = HealthClassification.WEAK;
        } else {
            classification = HealthClassification.CRITICAL;
        }

        String note = String.format(
                "Chấm điểm sức khỏe tài chính tự động theo bộ ngưỡng nhóm ngành '%s' (Đạt %s/100 - Phân loại: %s).",
                industryName != null ? industryName : "Đa ngành",
                overallScore.toPlainString(),
                classification.getDisplayName()
        );

        return ScoringResult.builder()
                .scoringStatus(AssessmentScoringStatus.COMPLETED)
                .overallScore(overallScore)
                .healthClassification(classification)
                .scoringNotes(note)
                .build();
    }
}
