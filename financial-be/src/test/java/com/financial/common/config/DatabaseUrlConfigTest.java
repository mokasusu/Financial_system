package com.financial.common.config;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class DatabaseUrlConfigTest {

    @Test
    @DisplayName("Resolves TiDB Cloud mysql:// URL with credentials and forces TLS sslMode=REQUIRED")
    void resolve_TiDbCloudMysqlUri_Success() {
        String raw = "mysql://35AxgDdSUh2FAor.root:mySecret@123@gateway01.ap-southeast-1.prod.aws.tidbcloud.com:4000/sys";

        DatabaseUrlConfig.ResolvedDataSource resolved = DatabaseUrlConfig.resolve(raw, "DISABLED");

        assertEquals("35AxgDdSUh2FAor.root", resolved.username());
        assertEquals("mySecret@123", resolved.password());
        assertTrue(resolved.jdbcUrl().startsWith("jdbc:mysql://gateway01.ap-southeast-1.prod.aws.tidbcloud.com:4000/sys?"));
        assertTrue(resolved.jdbcUrl().contains("sslMode=REQUIRED"));
        assertTrue(resolved.jdbcUrl().contains("useUnicode=true"));
        assertTrue(resolved.jdbcUrl().contains("serverTimezone=Asia/Ho_Chi_Minh"));
    }

    @Test
    @DisplayName("Preserves explicit sslMode from URL query parameters")
    void resolve_ExplicitSslModePreserved() {
        String raw = "mysql://user:pass%231@gateway01.ap-southeast-1.prod.aws.tidbcloud.com:4000/financial_system?sslMode=VERIFY_IDENTITY";

        DatabaseUrlConfig.ResolvedDataSource resolved = DatabaseUrlConfig.resolve(raw, "DISABLED");

        assertEquals("user", resolved.username());
        assertEquals("pass#1", resolved.password());
        assertTrue(resolved.jdbcUrl().contains("sslMode=VERIFY_IDENTITY"));
        assertFalse(resolved.jdbcUrl().contains("sslMode=REQUIRED"));
    }

    @Test
    @DisplayName("Accepts standard jdbc:mysql:// URL directly")
    void resolve_StandardJdbcUrl() {
        String raw = "jdbc:mysql://gateway01.ap-southeast-1.prod.aws.tidbcloud.com:4000/financial_system";

        DatabaseUrlConfig.ResolvedDataSource resolved = DatabaseUrlConfig.resolve(raw, "DISABLED");

        assertNull(resolved.username());
        assertNull(resolved.password());
        assertTrue(resolved.jdbcUrl().startsWith("jdbc:mysql://gateway01.ap-southeast-1.prod.aws.tidbcloud.com:4000/financial_system?"));
        assertTrue(resolved.jdbcUrl().contains("sslMode=REQUIRED"));
    }

    @Test
    @DisplayName("Uses fallback sslMode for non-TiDB local MySQL URL")
    void resolve_LocalMysqlUri() {
        String raw = "mysql://root:secret@localhost:3306/financial_system";

        DatabaseUrlConfig.ResolvedDataSource resolved = DatabaseUrlConfig.resolve(raw, "DISABLED");

        assertEquals("root", resolved.username());
        assertEquals("secret", resolved.password());
        assertTrue(resolved.jdbcUrl().contains("sslMode=DISABLED"));
        assertTrue(resolved.jdbcUrl().contains("allowPublicKeyRetrieval=true"));
    }
}
