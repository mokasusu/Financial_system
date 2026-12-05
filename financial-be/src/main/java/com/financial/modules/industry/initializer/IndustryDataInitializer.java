package com.financial.modules.industry.initializer;

import com.financial.modules.financialindicator.entity.FinancialRatioDefinition;
import com.financial.modules.financialindicator.repository.FinancialRatioDefinitionRepository;
import com.financial.modules.industry.entity.IndustryGroup;
import com.financial.modules.industry.entity.IndustryThreshold;
import com.financial.modules.industry.repository.IndustryGroupRepository;
import com.financial.modules.industry.repository.IndustryThresholdRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

@Slf4j
@Component
@Order(3)
@RequiredArgsConstructor
public class IndustryDataInitializer implements ApplicationRunner {

    private final IndustryGroupRepository groupRepository;
    private final IndustryThresholdRepository thresholdRepository;
    private final FinancialRatioDefinitionRepository ratioRepository;

    @Override
    @Transactional
    public void run(ApplicationArguments args) {
        log.info("Starting Industry Groups & Thresholds data initialization...");

        List<FinancialRatioDefinition> allRatios = ratioRepository.findAll();
        if (allRatios.isEmpty()) {
            log.warn("No FinancialRatioDefinition records found yet; skipping IndustryDataInitializer.");
            return;
        }

        Map<String, FinancialRatioDefinition> ratioMap = new HashMap<>();
        for (FinancialRatioDefinition r : allRatios) {
            ratioMap.put(r.getRatioCode().toUpperCase(), r);
        }

        for (IndustryPresetCatalog.GroupPreset preset : IndustryPresetCatalog.getStandardPresets()) {
            IndustryGroup group = groupRepository.findByGroupCodeIgnoreCase(preset.code())
                    .orElseGet(() -> {
                        IndustryGroup created = IndustryGroup.builder()
                                .groupCode(preset.code())
                                .groupName(preset.name())
                                .description(preset.description())
                                .isSystemDefault(true)
                                .isActive(true)
                                .build();
                        log.info("Seeded standard industry group: {} ({})", preset.name(), preset.code());
                        return groupRepository.save(created);
                    });

            for (IndustryPresetCatalog.ThresholdPreset tp : preset.thresholds()) {
                FinancialRatioDefinition ratioDef = ratioMap.get(tp.ratioCode().toUpperCase());
                if (ratioDef == null) {
                    continue;
                }
                if (!thresholdRepository.existsByIndustryGroupIdAndRatioDefinitionId(group.getId(), ratioDef.getId())) {
                    IndustryThreshold threshold = IndustryThreshold.builder()
                            .industryGroup(group)
                            .ratioDefinition(ratioDef)
                            .direction(tp.direction())
                            .safeThreshold(tp.safeThreshold())
                            .warningThreshold(tp.warningThreshold())
                            .industryBenchmark(tp.industryBenchmark())
                            .unit(tp.unit())
                            .isKeyRatio(tp.isKeyRatio())
                            .isActive(true)
                            .build();
                    thresholdRepository.save(threshold);
                }
            }
        }

        log.info("Industry Groups & Thresholds data initialization completed.");
    }
}
