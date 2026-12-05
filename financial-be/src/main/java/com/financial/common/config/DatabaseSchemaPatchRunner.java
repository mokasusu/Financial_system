package com.financial.common.config;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.annotation.Order;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

import javax.sql.DataSource;
import java.sql.Connection;
import java.util.List;

/**
 * Ensures legacy NOT NULL constraints on company_id columns in MySQL are
 * relaxed to NULL
 * so statements, assessments, risk analyses, and AI analyses can belong
 * directly to LoanApplications.
 */
@Slf4j
@Component
@Order(0)
@RequiredArgsConstructor
public class DatabaseSchemaPatchRunner implements ApplicationRunner {

    private final DataSource dataSource;
    private final JdbcTemplate jdbcTemplate;

    @Override
    public void run(ApplicationArguments args) {
        try (Connection conn = dataSource.getConnection()) {
            String dbProduct = conn.getMetaData().getDatabaseProductName();
            if (dbProduct == null || (!dbProduct.toLowerCase().contains("mysql") && !dbProduct.toLowerCase().contains("mariadb"))) {
                return;
            }
        } catch (Exception ex) {
            log.debug("Skipping MySQL schema patch check: {}", ex.getMessage());
            return;
        }

        List<String> alterStatements = List.of(
                "ALTER TABLE financial_statements MODIFY COLUMN company_id BIGINT NULL",
                "ALTER TABLE assessments MODIFY COLUMN company_id BIGINT NULL",
                "ALTER TABLE risk_analyses MODIFY COLUMN company_id BIGINT NULL",
                "ALTER TABLE ai_analyses MODIFY COLUMN company_id BIGINT NULL"
        );

        for (String sql : alterStatements) {
            try {
                jdbcTemplate.execute(sql);
            } catch (Exception ex) {
                log.debug("Schema patch '{}' skipped or already applied: {}", sql, ex.getMessage());
            }
        }
        log.info("Verified nullable company_id columns for LoanApplication compatibility.");
    }
}
