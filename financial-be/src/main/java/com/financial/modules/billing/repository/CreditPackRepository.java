package com.financial.modules.billing.repository;

import com.financial.modules.billing.entity.CreditPack;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface CreditPackRepository extends JpaRepository<CreditPack, Long> {
    Optional<CreditPack> findByCode(String code);

    List<CreditPack> findByActiveTrueOrderBySortOrderAsc();
}