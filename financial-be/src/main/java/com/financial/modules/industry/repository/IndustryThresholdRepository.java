package com.financial.modules.industry.repository;

import com.financial.modules.industry.entity.IndustryThreshold;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Optional;

@Repository
public interface IndustryThresholdRepository extends JpaRepository<IndustryThreshold, Long> {

    List<IndustryThreshold> findByIndustryGroupIdOrderByIdAsc(Long industryGroupId);

    List<IndustryThreshold> findByIndustryGroupIdAndIsActiveTrueOrderByIdAsc(Long industryGroupId);

    List<IndustryThreshold> findByIndustryGroupGroupCodeIgnoreCaseAndIsActiveTrue(String groupCode);

    Optional<IndustryThreshold> findByIndustryGroupIdAndRatioDefinitionRatioCode(Long industryGroupId, String ratioCode);

    boolean existsByIndustryGroupIdAndRatioDefinitionId(Long industryGroupId, Long ratioDefinitionId);

    long countByIndustryGroupId(Long industryGroupId);
}
