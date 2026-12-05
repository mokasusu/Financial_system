package com.financial.modules.financialstatement.repository;

import com.financial.modules.financialstatement.entity.FinancialStatement;
import com.financial.modules.financialstatement.enums.FinancialStatementStatus;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

@Repository
public interface FinancialStatementRepository extends JpaRepository<FinancialStatement, Long> {

    Optional<FinancialStatement> findByIdAndCompanyIdAndDeletedFalse(Long id, Long companyId);

    default Optional<FinancialStatement> findByIdAndCompanyId(Long id, Long companyId) {
        return findByIdAndCompanyIdAndDeletedFalse(id, companyId);
    }

    Optional<FinancialStatement> findByIdAndDeletedFalse(Long id);

    List<FinancialStatement> findByCompanyIdAndDeletedFalse(Long companyId);

    List<FinancialStatement> findByLoanApplicationIdAndDeletedFalseOrderByFiscalYearDescCreatedAtDesc(Long loanApplicationId);

    @EntityGraph(attributePaths = {"items", "items.draft"})
    @Query("SELECT DISTINCT fs FROM FinancialStatement fs WHERE fs.loanApplication.id = :loanApplicationId " +
           "AND fs.processingStatus = :processingStatus AND fs.isDraft = false AND fs.deleted = false")
    List<FinancialStatement> findConfirmedByLoanApplicationIdAndProcessingStatus(
            @Param("loanApplicationId") Long loanApplicationId,
            @Param("processingStatus") FinancialStatementStatus processingStatus
    );

    long countByLoanApplicationIdAndDeletedFalse(Long loanApplicationId);

    long countByLoanApplicationIdAndProcessingStatusAndDeletedFalse(
            Long loanApplicationId,
            FinancialStatementStatus processingStatus
    );

    @Query("SELECT fs FROM FinancialStatement fs WHERE fs.company.id = :companyId " +
           "AND fs.deleted = false AND fs.isDraft = false " +
           "AND (:fiscalYear IS NULL OR fs.fiscalYear = :fiscalYear) " +
           "AND (:period IS NULL OR fs.period = :period) " +
           "AND (:status IS NULL OR fs.processingStatus = :status)")
    Page<FinancialStatement> findByCompanyIdWithFilters(
            @Param("companyId") Long companyId,
            @Param("fiscalYear") Integer fiscalYear,
            @Param("period") String period,
            @Param("status") FinancialStatementStatus status,
            Pageable pageable);

    @Query("SELECT fs FROM FinancialStatement fs WHERE fs.loanApplication.id = :loanApplicationId " +
           "AND fs.deleted = false " +
           "AND (:includeDrafts = true OR fs.isDraft = false) " +
           "AND (:fiscalYear IS NULL OR fs.fiscalYear = :fiscalYear) " +
           "AND (:period IS NULL OR fs.period = :period) " +
           "AND (:status IS NULL OR fs.processingStatus = :status)")
    Page<FinancialStatement> findByLoanApplicationIdWithFilters(
            @Param("loanApplicationId") Long loanApplicationId,
            @Param("includeDrafts") boolean includeDrafts,
            @Param("fiscalYear") Integer fiscalYear,
            @Param("period") String period,
            @Param("status") FinancialStatementStatus status,
            Pageable pageable);

    List<FinancialStatement> findByIsDraftTrueAndCreatedAtBefore(LocalDateTime threshold);
}
