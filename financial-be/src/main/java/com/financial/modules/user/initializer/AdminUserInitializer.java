package com.financial.modules.user.initializer;

import com.financial.modules.user.entity.User;
import com.financial.modules.user.enums.AuthProvider;
import com.financial.modules.user.enums.UserRole;
import com.financial.modules.user.enums.UserStatus;
import com.financial.modules.user.repository.UserRepository;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.annotation.Order;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Seeds (or promotes) the initial administrator account from environment configuration.
 * Does nothing unless both app.admin.email and app.admin.password are provided.
 */
@Slf4j
@Component
@Order(1)
public class AdminUserInitializer implements ApplicationRunner {

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;
    private final String adminEmail;
    private final String adminPassword;

    public AdminUserInitializer(
            UserRepository userRepository,
            PasswordEncoder passwordEncoder,
            @Value("${app.admin.email:}") String adminEmail,
            @Value("${app.admin.password:}") String adminPassword) {
        this.userRepository = userRepository;
        this.passwordEncoder = passwordEncoder;
        this.adminEmail = adminEmail == null ? "" : adminEmail.trim();
        this.adminPassword = adminPassword == null ? "" : adminPassword;
    }

    @Override
    @Transactional
    public void run(ApplicationArguments args) {
        if (adminEmail.isEmpty()) {
            log.info("app.admin.email not configured - skipping admin seeding");
            return;
        }

        userRepository.findByEmail(adminEmail).ifPresentOrElse(existing -> {
            if (existing.getRole() != UserRole.ADMIN) {
                existing.setRole(UserRole.ADMIN);
                userRepository.save(existing);
                log.info("Promoted existing user {} to ADMIN", adminEmail);
            }
        }, () -> {
            if (adminPassword.isEmpty()) {
                log.warn("app.admin.password not configured - cannot create admin {}", adminEmail);
                return;
            }
            userRepository.save(User.builder()
                    .fullName("Administrator")
                    .email(adminEmail)
                    .password(passwordEncoder.encode(adminPassword))
                    .role(UserRole.ADMIN)
                    .status(UserStatus.ACTIVE)
                    .provider(AuthProvider.LOCAL)
                    .build());
            log.info("Created initial ADMIN account {}", adminEmail);
        });
    }
}
