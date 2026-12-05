package com.financial.modules.industry.service;

import com.financial.modules.industry.dto.*;
import com.financial.modules.industry.entity.IndustryGroup;
import com.financial.modules.industry.entity.IndustryThreshold;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

public interface IndustryService {

    List<IndustryGroupResponse> getAllGroups(boolean activeOnly);

    IndustryGroupResponse getGroupById(Long id);

    IndustryGroupResponse createGroup(IndustryGroupRequest request);

    IndustryGroupResponse updateGroup(Long id, IndustryGroupUpdateRequest request);

    List<IndustryThresholdResponse> getThresholdsByGroupId(Long groupId);

    List<IndustryThresholdResponse> bulkUpdateThresholds(Long groupId, IndustryThresholdBulkUpdateRequest request);

    List<IndustryThresholdResponse> resetThresholdsToPreset(Long groupId);

    /**
     * Resolves an IndustryGroup entity by ID, falling back to GENERAL if null.
     */
    IndustryGroup resolveGroupOrDefault(Long groupId);

    /**
     * Returns map of ratioCode (uppercase) -> IndustryThreshold for a given group,
     * falling back to GENERAL for any missing ratios.
     */
    Map<String, IndustryThreshold> getEffectiveThresholdMap(Long industryGroupId);

    /**
     * Normalizes raw ratio calculation value (e.g., converting 0.50 DEBT_RATIO to 50.00%)
     * and evaluates into "SAFE", "WARNING", "DANGER", or "INSUFFICIENT_DATA".
     */
    RatioBandEvaluation evaluateRatioBand(String ratioCode, BigDecimal rawCalculatedValue, IndustryThreshold threshold);

    record RatioBandEvaluation(
            String band,            // "SAFE" | "WARNING" | "DANGER" | "INSUFFICIENT_DATA"
            String vietnameseLabel, // "AN TOÀN" | "LƯU Ý" | "CẢNH BÁO" | "CHƯA ĐỦ DỮ LIỆU"
            BigDecimal normalizedValue,
            String explanation
    ) {
    }
}
