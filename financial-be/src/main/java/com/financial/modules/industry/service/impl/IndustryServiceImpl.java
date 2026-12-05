package com.financial.modules.industry.service.impl;

import com.financial.common.exception.DuplicateIndustryGroupException;
import com.financial.common.exception.IndustryGroupNotFoundException;
import com.financial.common.exception.InvalidIndustryThresholdException;
import com.financial.modules.financialindicator.entity.FinancialRatioDefinition;
import com.financial.modules.financialindicator.enums.EvaluationDirection;
import com.financial.modules.financialindicator.enums.FinancialUnit;
import com.financial.modules.financialindicator.repository.FinancialRatioDefinitionRepository;
import com.financial.modules.industry.dto.*;
import com.financial.modules.industry.entity.IndustryGroup;
import com.financial.modules.industry.entity.IndustryThreshold;
import com.financial.modules.industry.initializer.IndustryPresetCatalog;
import com.financial.modules.industry.repository.IndustryGroupRepository;
import com.financial.modules.industry.repository.IndustryThresholdRepository;
import com.financial.modules.industry.service.IndustryService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;

@Slf4j
@Service
@RequiredArgsConstructor
public class IndustryServiceImpl implements IndustryService {

    private static final Set<String> DECIMAL_STORED_PERCENT_RATIOS = Set.of("DEBT_RATIO", "EQUITY_RATIO");

    private final IndustryGroupRepository groupRepository;
    private final IndustryThresholdRepository thresholdRepository;
    private final FinancialRatioDefinitionRepository ratioRepository;

    @Override
    @Transactional(readOnly = true)
    public List<IndustryGroupResponse> getAllGroups(boolean activeOnly) {
        List<IndustryGroup> groups = activeOnly
                ? groupRepository.findByIsActiveTrueOrderByIdAsc()
                : groupRepository.findAllByOrderByIdAsc();
        return groups.stream().map(this::toGroupResponse).toList();
    }

    @Override
    @Transactional(readOnly = true)
    public IndustryGroupResponse getGroupById(Long id) {
        IndustryGroup group = groupRepository.findById(id)
                .orElseThrow(() -> new IndustryGroupNotFoundException(id));
        return toGroupResponse(group);
    }

    @Override
    @Transactional
    public IndustryGroupResponse createGroup(IndustryGroupRequest request) {
        String normalizedCode = normalizeGroupCode(request.getGroupCode());
        if (groupRepository.existsByGroupCodeIgnoreCase(normalizedCode)) {
            throw new DuplicateIndustryGroupException("Mã nhóm ngành đã tồn tại: " + normalizedCode);
        }

        IndustryGroup group = IndustryGroup.builder()
                .groupCode(normalizedCode)
                .groupName(request.getGroupName().trim())
                .description(request.getDescription() != null ? request.getDescription().trim() : null)
                .isSystemDefault(false)
                .isActive(true)
                .build();
        IndustryGroup savedGroup = groupRepository.save(group);

        // Clone thresholds from baseGroupCode or GENERAL
        String baseCode = (request.getBaseGroupCode() != null && !request.getBaseGroupCode().isBlank())
                ? request.getBaseGroupCode().trim().toUpperCase()
                : IndustryPresetCatalog.DEFAULT_GROUP_CODE;

        List<IndustryThreshold> baseThresholds = thresholdRepository.findByIndustryGroupGroupCodeIgnoreCaseAndIsActiveTrue(baseCode);
        if (baseThresholds.isEmpty()) {
            seedFromPresetCatalog(savedGroup, IndustryPresetCatalog.DEFAULT_GROUP_CODE);
        } else {
            for (IndustryThreshold base : baseThresholds) {
                IndustryThreshold cloned = IndustryThreshold.builder()
                        .industryGroup(savedGroup)
                        .ratioDefinition(base.getRatioDefinition())
                        .direction(base.getDirection())
                        .safeThreshold(base.getSafeThreshold())
                        .warningThreshold(base.getWarningThreshold())
                        .industryBenchmark(base.getIndustryBenchmark())
                        .unit(base.getUnit())
                        .isKeyRatio(base.getIsKeyRatio())
                        .isActive(true)
                        .build();
                thresholdRepository.save(cloned);
            }
        }

        return toGroupResponse(savedGroup);
    }

    @Override
    @Transactional
    public IndustryGroupResponse updateGroup(Long id, IndustryGroupUpdateRequest request) {
        IndustryGroup group = groupRepository.findById(id)
                .orElseThrow(() -> new IndustryGroupNotFoundException(id));

        group.setGroupName(request.getGroupName().trim());
        if (request.getDescription() != null) {
            group.setDescription(request.getDescription().trim());
        }
        if (request.getIsActive() != null) {
            if (!request.getIsActive() && IndustryPresetCatalog.DEFAULT_GROUP_CODE.equalsIgnoreCase(group.getGroupCode())) {
                throw new InvalidIndustryThresholdException("Không thể vô hiệu hóa nhóm ngành mặc định (GENERAL).");
            }
            group.setIsActive(request.getIsActive());
        }

        IndustryGroup updated = groupRepository.save(group);
        return toGroupResponse(updated);
    }

    @Override
    @Transactional(readOnly = true)
    public List<IndustryThresholdResponse> getThresholdsByGroupId(Long groupId) {
        IndustryGroup group = groupRepository.findById(groupId)
                .orElseThrow(() -> new IndustryGroupNotFoundException(groupId));

        List<IndustryThreshold> thresholds = thresholdRepository.findByIndustryGroupIdOrderByIdAsc(group.getId());
        return thresholds.stream().map(t -> toThresholdResponse(group, t)).toList();
    }

    @Override
    @Transactional
    public List<IndustryThresholdResponse> bulkUpdateThresholds(Long groupId, IndustryThresholdBulkUpdateRequest request) {
        IndustryGroup group = groupRepository.findById(groupId)
                .orElseThrow(() -> new IndustryGroupNotFoundException(groupId));

        List<IndustryThreshold> existingList = thresholdRepository.findByIndustryGroupIdOrderByIdAsc(group.getId());
        Map<String, IndustryThreshold> existingMap = new HashMap<>();
        for (IndustryThreshold t : existingList) {
            existingMap.put(t.getRatioDefinition().getRatioCode().toUpperCase(), t);
        }

        int keyRatioCount = 0;
        for (IndustryThresholdBulkUpdateRequest.ThresholdItemUpdate item : request.getThresholds()) {
            String code = item.getRatioCode().trim().toUpperCase();
            IndustryThreshold target = existingMap.get(code);
            if (target == null) {
                Optional<FinancialRatioDefinition> ratioOpt = ratioRepository.findByRatioCode(code);
                if (ratioOpt.isEmpty()) {
                    throw new InvalidIndustryThresholdException("Không tìm thấy định nghĩa chỉ số: " + code);
                }
                FinancialRatioDefinition ratioDef = ratioOpt.get();
                target = IndustryThreshold.builder()
                        .industryGroup(group)
                        .ratioDefinition(ratioDef)
                        .direction(item.getDirection() != null ? item.getDirection() : EvaluationDirection.HIGHER_IS_BETTER)
                        .unit(ratioDef.getUnit())
                        .isKeyRatio(Boolean.TRUE.equals(item.getIsKeyRatio()))
                        .isActive(true)
                        .build();
                existingMap.put(code, target);
            }

            EvaluationDirection dir = item.getDirection() != null ? item.getDirection() : target.getDirection();
            validateThresholdOrdering(code, dir, item.getSafeThreshold(), item.getWarningThreshold());

            target.setDirection(dir);
            target.setSafeThreshold(item.getSafeThreshold());
            target.setWarningThreshold(item.getWarningThreshold());
            target.setIndustryBenchmark(item.getIndustryBenchmark());
            if (item.getIsKeyRatio() != null) {
                target.setIsKeyRatio(item.getIsKeyRatio());
            }
        }

        for (IndustryThreshold t : existingMap.values()) {
            if (Boolean.TRUE.equals(t.getIsKeyRatio())) {
                keyRatioCount++;
            }
        }
        if (keyRatioCount > 8) {
            throw new InvalidIndustryThresholdException("Biểu đồ so sánh ngưỡng ngành cho phép chọn tối đa 8 tỷ số trọng yếu.");
        }

        thresholdRepository.saveAll(existingMap.values());
        return thresholdRepository.findByIndustryGroupIdOrderByIdAsc(group.getId())
                .stream()
                .map(t -> toThresholdResponse(group, t))
                .toList();
    }

    @Override
    @Transactional
    public List<IndustryThresholdResponse> resetThresholdsToPreset(Long groupId) {
        IndustryGroup group = groupRepository.findById(groupId)
                .orElseThrow(() -> new IndustryGroupNotFoundException(groupId));

        Map<String, IndustryPresetCatalog.ThresholdPreset> presetMap =
                IndustryPresetCatalog.getPresetMapForGroup(group.getGroupCode());

        List<IndustryThreshold> existingList = thresholdRepository.findByIndustryGroupIdOrderByIdAsc(group.getId());
        Map<String, IndustryThreshold> existingMap = new HashMap<>();
        for (IndustryThreshold t : existingList) {
            existingMap.put(t.getRatioDefinition().getRatioCode().toUpperCase(), t);
        }

        for (IndustryPresetCatalog.ThresholdPreset preset : presetMap.values()) {
            IndustryThreshold target = existingMap.get(preset.ratioCode());
            if (target != null) {
                target.setDirection(preset.direction());
                target.setSafeThreshold(preset.safeThreshold());
                target.setWarningThreshold(preset.warningThreshold());
                target.setIndustryBenchmark(preset.industryBenchmark());
                target.setUnit(preset.unit());
                target.setIsKeyRatio(preset.isKeyRatio());
                thresholdRepository.save(target);
            }
        }

        if (existingList.isEmpty()) {
            seedFromPresetCatalog(group, group.getGroupCode());
        }

        return thresholdRepository.findByIndustryGroupIdOrderByIdAsc(group.getId())
                .stream()
                .map(t -> toThresholdResponse(group, t))
                .toList();
    }

    @Override
    @Transactional(readOnly = true)
    public IndustryGroup resolveGroupOrDefault(Long groupId) {
        if (groupId != null) {
            Optional<IndustryGroup> found = groupRepository.findById(groupId);
            if (found.isPresent()) {
                return found.get();
            }
        }
        return groupRepository.findByGroupCodeIgnoreCase(IndustryPresetCatalog.DEFAULT_GROUP_CODE)
                .orElseGet(() -> groupRepository.findAllByOrderByIdAsc().stream().findFirst().orElse(null));
    }

    @Override
    @Transactional(readOnly = true)
    public Map<String, IndustryThreshold> getEffectiveThresholdMap(Long industryGroupId) {
        Map<String, IndustryThreshold> result = new LinkedHashMap<>();

        List<IndustryThreshold> generalList = thresholdRepository
                .findByIndustryGroupGroupCodeIgnoreCaseAndIsActiveTrue(IndustryPresetCatalog.DEFAULT_GROUP_CODE);
        for (IndustryThreshold t : generalList) {
            result.put(t.getRatioDefinition().getRatioCode().toUpperCase(), t);
        }

        if (industryGroupId != null) {
            List<IndustryThreshold> specificList = thresholdRepository
                    .findByIndustryGroupIdAndIsActiveTrueOrderByIdAsc(industryGroupId);
            for (IndustryThreshold t : specificList) {
                result.put(t.getRatioDefinition().getRatioCode().toUpperCase(), t);
            }
        }

        return result;
    }

    @Override
    public RatioBandEvaluation evaluateRatioBand(String ratioCode, BigDecimal rawCalculatedValue, IndustryThreshold threshold) {
        if (rawCalculatedValue == null || threshold == null) {
            return new RatioBandEvaluation(
                    "INSUFFICIENT_DATA",
                    "CHƯA ĐỦ DỮ LIỆU",
                    null,
                    "Chưa đủ dữ liệu tính toán để đối chiếu với ngưỡng ngành."
            );
        }

        String code = ratioCode != null ? ratioCode.trim().toUpperCase() : "";
        BigDecimal normalized = rawCalculatedValue;

        // DEBT_RATIO and EQUITY_RATIO are computed as raw ratio (e.g. 0.50) while configured as PERCENT (50.00%)
        if (threshold.getUnit() == FinancialUnit.PERCENT && DECIMAL_STORED_PERCENT_RATIOS.contains(code)) {
            if (normalized.abs().compareTo(BigDecimal.valueOf(2)) <= 0 && normalized.compareTo(BigDecimal.ZERO) != 0) {
                normalized = normalized.multiply(BigDecimal.valueOf(100)).setScale(2, RoundingMode.HALF_UP);
            }
        }

        BigDecimal safe = threshold.getSafeThreshold();
        BigDecimal warning = threshold.getWarningThreshold();
        BigDecimal benchmark = threshold.getIndustryBenchmark();
        EvaluationDirection dir = threshold.getDirection();
        String unitDisplay = getUnitSuffix(threshold.getUnit());
        String industryName = threshold.getIndustryGroup() != null
                ? threshold.getIndustryGroup().getGroupName()
                : "Chuẩn ngành";

        String band;
        String label;
        if (dir == EvaluationDirection.LOWER_IS_BETTER) {
            if (normalized.compareTo(safe) <= 0) {
                band = "SAFE";
                label = "AN TOÀN";
            } else if (normalized.compareTo(warning) <= 0) {
                band = "WARNING";
                label = "LƯU Ý";
            } else {
                band = "DANGER";
                label = "CẢNH BÁO";
            }
        } else {
            if (normalized.compareTo(safe) >= 0) {
                band = "SAFE";
                label = "AN TOÀN";
            } else if (normalized.compareTo(warning) >= 0) {
                band = "WARNING";
                label = "LƯU Ý";
            } else {
                band = "DANGER";
                label = "CẢNH BÁO";
            }
        }

        String opSafe = dir == EvaluationDirection.LOWER_IS_BETTER ? "<=" : ">=";
        String explanation = String.format(
                "Kết quả %s%s thuộc mức %s theo nhóm ngành '%s' (Mốc an toàn %s %s%s, Trung bình ngành %s%s).",
                normalized.stripTrailingZeros().toPlainString(),
                unitDisplay,
                label,
                industryName,
                opSafe,
                safe.stripTrailingZeros().toPlainString(),
                unitDisplay,
                benchmark.stripTrailingZeros().toPlainString(),
                unitDisplay
        );

        return new RatioBandEvaluation(band, label, normalized, explanation);
    }

    private void validateThresholdOrdering(
            String ratioCode,
            EvaluationDirection direction,
            BigDecimal safeThreshold,
            BigDecimal warningThreshold
    ) {
        if (direction == EvaluationDirection.LOWER_IS_BETTER) {
            if (safeThreshold.compareTo(warningThreshold) > 0) {
                throw new InvalidIndustryThresholdException(String.format(
                        "Chỉ số %s (càng thấp càng tốt): Mốc An toàn (%s) không được lớn hơn Mốc Lưu ý (%s).",
                        ratioCode, safeThreshold.toPlainString(), warningThreshold.toPlainString()
                ));
            }
        } else {
            if (safeThreshold.compareTo(warningThreshold) < 0) {
                throw new InvalidIndustryThresholdException(String.format(
                        "Chỉ số %s (càng cao càng tốt): Mốc An toàn (%s) không được nhỏ hơn Mốc Lưu ý (%s).",
                        ratioCode, safeThreshold.toPlainString(), warningThreshold.toPlainString()
                ));
            }
        }
    }

    private void seedFromPresetCatalog(IndustryGroup group, String presetCode) {
        Map<String, IndustryPresetCatalog.ThresholdPreset> presetMap = IndustryPresetCatalog.getPresetMapForGroup(presetCode);
        for (IndustryPresetCatalog.ThresholdPreset tp : presetMap.values()) {
            ratioRepository.findByRatioCode(tp.ratioCode()).ifPresent(ratioDef -> {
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
            });
        }
    }

    private String normalizeGroupCode(String raw) {
        return raw.trim().toUpperCase().replaceAll("[^A-Z0-9_]", "_");
    }

    private String getUnitSuffix(FinancialUnit unit) {
        if (unit == null) return "";
        return switch (unit) {
            case PERCENT -> "%";
            case TIMES -> " lần";
            case VND -> " VNĐ";
        };
    }

    private IndustryGroupResponse toGroupResponse(IndustryGroup g) {
        return IndustryGroupResponse.builder()
                .id(g.getId())
                .groupCode(g.getGroupCode())
                .groupName(g.getGroupName())
                .description(g.getDescription())
                .isSystemDefault(g.getIsSystemDefault())
                .isActive(g.getIsActive())
                .thresholdCount(thresholdRepository.countByIndustryGroupId(g.getId()))
                .createdAt(g.getCreatedAt())
                .updatedAt(g.getUpdatedAt())
                .build();
    }

    private IndustryThresholdResponse toThresholdResponse(IndustryGroup group, IndustryThreshold t) {
        FinancialRatioDefinition r = t.getRatioDefinition();
        return IndustryThresholdResponse.builder()
                .id(t.getId())
                .industryGroupId(group.getId())
                .industryGroupCode(group.getGroupCode())
                .industryGroupName(group.getGroupName())
                .ratioCode(r.getRatioCode())
                .ratioName(r.getRatioName())
                .category(r.getCategory())
                .formulaExpression(r.getFormulaExpression())
                .direction(t.getDirection())
                .safeThreshold(t.getSafeThreshold())
                .warningThreshold(t.getWarningThreshold())
                .industryBenchmark(t.getIndustryBenchmark())
                .unit(t.getUnit())
                .isCoreKpi(r.getIsCoreKpi())
                .isKeyRatio(t.getIsKeyRatio())
                .description(r.getDescription())
                .updatedAt(t.getUpdatedAt())
                .build();
    }
}
