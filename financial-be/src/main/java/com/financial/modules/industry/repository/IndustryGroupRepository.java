package com.financial.modules.industry.repository;

import com.financial.modules.industry.entity.IndustryGroup;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Optional;

@Repository
public interface IndustryGroupRepository extends JpaRepository<IndustryGroup, Long> {

    Optional<IndustryGroup> findByGroupCodeIgnoreCase(String groupCode);

    boolean existsByGroupCodeIgnoreCase(String groupCode);

    boolean existsByGroupCodeIgnoreCaseAndIdNot(String groupCode, Long id);

    List<IndustryGroup> findByIsActiveTrueOrderByIdAsc();

    List<IndustryGroup> findAllByOrderByIdAsc();
}
