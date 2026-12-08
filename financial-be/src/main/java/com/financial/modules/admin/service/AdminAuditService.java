package com.financial.modules.admin.service;

import com.financial.modules.admin.entity.AdminAuditLog;
import com.financial.modules.admin.repository.AdminAuditLogRepository;
import com.financial.modules.auth.security.UserPrincipal;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Service;

@Service
public class AdminAuditService {

    private final AdminAuditLogRepository repository;

    public AdminAuditService(AdminAuditLogRepository repository) {
        this.repository = repository;
    }

    /** Records an action performed by the currently authenticated admin. Joins the caller's transaction. */
    public void record(String action, String targetType, Long targetId, String detail) {
        Long adminId = null;
        String adminEmail = null;
        Authentication auth = SecurityContextHolder.getContext().getAuthentication();
        if (auth != null && auth.getPrincipal() instanceof UserPrincipal principal) {
            adminId = principal.getId();
            adminEmail = principal.getEmail();
        }
        repository.save(AdminAuditLog.builder()
                .adminId(adminId)
                .adminEmail(adminEmail)
                .action(action)
                .targetType(targetType)
                .targetId(targetId)
                .detail(detail != null && detail.length() > 2000 ? detail.substring(0, 2000) : detail)
                .build());
    }
}