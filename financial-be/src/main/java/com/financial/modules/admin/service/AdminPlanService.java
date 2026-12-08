package com.financial.modules.admin.service;

import com.financial.modules.admin.dto.AdminCreditPackResponse;
import com.financial.modules.admin.dto.AdminPlanResponse;
import com.financial.modules.admin.dto.CreditPackUpsertRequest;
import com.financial.modules.admin.dto.PlanUpsertRequest;
import com.financial.modules.billing.entity.CreditPack;
import com.financial.modules.billing.entity.Plan;
import com.financial.modules.billing.repository.CreditPackRepository;
import com.financial.modules.billing.repository.PlanRepository;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

/**
 * Admin management of plans and credit packs. Plans/packs are never hard-deleted (purchase history references
 * them); they are deactivated instead. Editing a plan never changes already-running subscriptions because
 * those snapshot their quota at activation.
 */
@Service
public class AdminPlanService {

    private final PlanRepository planRepository;
    private final CreditPackRepository packRepository;
    private final AdminAuditService audit;

    public AdminPlanService(PlanRepository planRepository, CreditPackRepository packRepository, AdminAuditService audit) {
        this.planRepository = planRepository;
        this.packRepository = packRepository;
        this.audit = audit;
    }

    @Transactional(readOnly = true)
    public List<AdminPlanResponse> listPlans() {
        return planRepository.findAll(Sort.by("sortOrder", "id")).stream().map(AdminPlanResponse::from).toList();
    }

    @Transactional
    public AdminPlanResponse createPlan(PlanUpsertRequest req) {
        String code = req.code() == null ? "" : req.code().trim();
        if (code.isEmpty()) {
            throw new IllegalArgumentException("Mã gói (code) là bắt buộc khi tạo mới");
        }
        if (planRepository.findByCode(code).isPresent()) {
            throw new IllegalArgumentException("Mã gói đã tồn tại: " + code);
        }
        Plan plan = planRepository.save(Plan.builder()
                .code(code)
                .name(req.name().trim())
                .description(req.description())
                .price(req.price())
                .billingCycle(req.billingCycle())
                .ocrQuota(req.ocrQuota())
                .aiQuota(req.aiQuota())
                .exportQuota(req.exportQuota())
                .active(req.active() == null || req.active())
                .sortOrder(req.sortOrder() == null ? 0 : req.sortOrder())
                .build());
        audit.record("PLAN_CREATE", "PLAN", plan.getId(), describe(plan));
        return AdminPlanResponse.from(plan);
    }

    @Transactional
    public AdminPlanResponse updatePlan(Long id, PlanUpsertRequest req) {
        Plan plan = planRepository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy gói cước ID: " + id));
        String before = describe(plan);
        plan.setName(req.name().trim());
        plan.setDescription(req.description());
        plan.setPrice(req.price());
        plan.setBillingCycle(req.billingCycle());
        plan.setOcrQuota(req.ocrQuota());
        plan.setAiQuota(req.aiQuota());
        plan.setExportQuota(req.exportQuota());
        if (req.active() != null) {
            plan.setActive(req.active());
        }
        if (req.sortOrder() != null) {
            plan.setSortOrder(req.sortOrder());
        }
        Plan saved = planRepository.save(plan);
        audit.record("PLAN_UPDATE", "PLAN", id, before + " -> " + describe(saved));
        return AdminPlanResponse.from(saved);
    }

    @Transactional
    public AdminPlanResponse setPlanActive(Long id, boolean active) {
        Plan plan = planRepository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy gói cước ID: " + id));
        plan.setActive(active);
        audit.record(active ? "PLAN_ACTIVATE" : "PLAN_DEACTIVATE", "PLAN", id, plan.getCode());
        return AdminPlanResponse.from(planRepository.save(plan));
    }

    @Transactional(readOnly = true)
    public List<AdminCreditPackResponse> listPacks() {
        return packRepository.findAll(Sort.by("sortOrder", "id")).stream().map(AdminCreditPackResponse::from).toList();
    }

    @Transactional
    public AdminCreditPackResponse createPack(CreditPackUpsertRequest req) {
        String code = req.code() == null ? "" : req.code().trim();
        if (code.isEmpty()) {
            throw new IllegalArgumentException("Mã gói lượt (code) là bắt buộc khi tạo mới");
        }
        if (packRepository.findByCode(code).isPresent()) {
            throw new IllegalArgumentException("Mã gói lượt đã tồn tại: " + code);
        }
        CreditPack pack = packRepository.save(CreditPack.builder()
                .code(code)
                .name(req.name().trim())
                .feature(req.feature())
                .quantity(req.quantity())
                .price(req.price())
                .active(req.active() == null || req.active())
                .sortOrder(req.sortOrder() == null ? 0 : req.sortOrder())
                .build());
        audit.record("PACK_CREATE", "CREDIT_PACK", pack.getId(), code + " " + pack.getFeature() + " x" + pack.getQuantity());
        return AdminCreditPackResponse.from(pack);
    }

    @Transactional
    public AdminCreditPackResponse updatePack(Long id, CreditPackUpsertRequest req) {
        CreditPack pack = packRepository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy gói lượt ID: " + id));
        pack.setName(req.name().trim());
        pack.setFeature(req.feature());
        pack.setQuantity(req.quantity());
        pack.setPrice(req.price());
        if (req.active() != null) {
            pack.setActive(req.active());
        }
        if (req.sortOrder() != null) {
            pack.setSortOrder(req.sortOrder());
        }
        CreditPack saved = packRepository.save(pack);
        audit.record("PACK_UPDATE", "CREDIT_PACK", id,
                saved.getCode() + " " + saved.getFeature() + " x" + saved.getQuantity() + " @" + saved.getPrice());
        return AdminCreditPackResponse.from(saved);
    }

    @Transactional
    public AdminCreditPackResponse setPackActive(Long id, boolean active) {
        CreditPack pack = packRepository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy gói lượt ID: " + id));
        pack.setActive(active);
        audit.record(active ? "PACK_ACTIVATE" : "PACK_DEACTIVATE", "CREDIT_PACK", id, pack.getCode());
        return AdminCreditPackResponse.from(packRepository.save(pack));
    }

    private String describe(Plan p) {
        return p.getCode() + " price=" + p.getPrice() + " " + p.getBillingCycle()
                + " ocr=" + p.getOcrQuota() + " ai=" + p.getAiQuota() + " export=" + p.getExportQuota()
                + " active=" + p.getActive();
    }
}