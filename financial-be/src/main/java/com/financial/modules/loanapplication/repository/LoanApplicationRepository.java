package com.financial.modules.loanapplication.repository;

import com.financial.modules.loanapplication.entity.LoanApplication;
import com.financial.modules.loanapplication.enums.LoanWorkflowStatus;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Optional;

@Repository
public interface LoanApplicationRepository extends JpaRepository<LoanApplication, Long> {

    Optional<LoanApplication> findByIdAndCreatedByIdAndDeletedFalse(Long id, Long userId);

    Optional<LoanApplication> findTopByCreatedByIdAndDeletedFalseOrderByUpdatedAtDesc(Long userId);

    Optional<LoanApplication> findTopByCreatedByIdAndTaxCodeIgnoreCaseAndDeletedFalseOrderByUpdatedAtDesc(
            Long userId,
            String taxCode
    );

    List<LoanApplication> findByCreatedByIdAndDeletedFalseOrderByUpdatedAtDesc(Long userId);

    boolean existsByCreatedByIdAndDeletedFalse(Long userId);

    @Query("SELECT la FROM LoanApplication la WHERE la.createdBy.id = :userId " +
           "AND la.deleted = false " +
           "AND (:industryGroupId IS NULL OR la.industryGroup.id = :industryGroupId) " +
           "AND (:status IS NULL OR la.workflowStatus = :status) " +
           "AND (:keyword IS NULL OR :keyword = '' " +
           "     OR LOWER(la.companyName) LIKE LOWER(CONCAT('%', :keyword, '%')) " +
           "     OR LOWER(COALESCE(la.taxCode, '')) LIKE LOWER(CONCAT('%', :keyword, '%')) " +
           "     OR LOWER(la.applicationCode) LIKE LOWER(CONCAT('%', :keyword, '%')))")
    Page<LoanApplication> searchByUserWithFilters(
            @Param("userId") Long userId,
            @Param("keyword") String keyword,
            @Param("industryGroupId") Long industryGroupId,
            @Param("status") LoanWorkflowStatus status,
            Pageable pageable
    );
}
