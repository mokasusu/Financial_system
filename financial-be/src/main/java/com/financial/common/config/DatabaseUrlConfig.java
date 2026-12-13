package com.financial.common.config;

import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.BeansException;
import org.springframework.beans.factory.config.BeanPostProcessor;
import org.springframework.boot.jdbc.autoconfigure.DataSourceProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.stream.Collectors;

/**
 * Resolves {@code DB_URL} / {@code DATABASE_URL} from {@code .env} or environment variables
 * into Spring Boot {@link DataSourceProperties}.
 *
 * <p>Supports both URI format ({@code mysql://user:pass@host:port/db}) and JDBC format
 * ({@code jdbc:mysql://host:port/db}). Automatically enforces TLS ({@code sslMode=REQUIRED})
 * for TiDB Cloud hosts when no explicit SSL parameter is supplied in the URL.
 */
@Slf4j
@Configuration
public class DatabaseUrlConfig {

    public record ResolvedDataSource(String jdbcUrl, String username, String password) {}

    @Bean
    public static BeanPostProcessor databaseUrlBeanPostProcessor(Environment environment) {
        return new BeanPostProcessor() {
            @Override
            public Object postProcessAfterInitialization(Object bean, String beanName) throws BeansException {
                if (bean instanceof DataSourceProperties properties) {
                    String rawUrl = environment.getProperty("app.database.url", "").trim();
                    if (!rawUrl.isEmpty()) {
                        String fallbackSslMode = environment.getProperty("app.database.ssl-mode", "").trim();
                        ResolvedDataSource resolved = resolve(rawUrl, fallbackSslMode);
                        properties.setUrl(resolved.jdbcUrl());
                        if (resolved.username() != null) {
                            properties.setUsername(resolved.username());
                        }
                        if (resolved.password() != null) {
                            properties.setPassword(resolved.password());
                        }
                        log.info("Configured DataSource from DB_URL -> {} (user={})",
                                resolved.jdbcUrl(),
                                properties.getUsername());
                    }
                }
                return bean;
            }
        };
    }

    public static ResolvedDataSource resolve(String rawUrl, String fallbackSslMode) {
        String trimmed = rawUrl.trim();
        if (trimmed.startsWith("jdbc:")) {
            String host = extractHostFromJdbc(trimmed);
            String finalUrl = ensureQueryDefaults(trimmed, host, fallbackSslMode);
            return new ResolvedDataSource(finalUrl, null, null);
        }

        if (trimmed.startsWith("mysql://") || trimmed.startsWith("mysql2://")) {
            int schemeEnd = trimmed.indexOf("://") + 3;
            String remainder = trimmed.substring(schemeEnd);

            String query = "";
            int qIdx = remainder.indexOf('?');
            if (qIdx >= 0) {
                query = remainder.substring(qIdx + 1);
                remainder = remainder.substring(0, qIdx);
            }

            String path = "";
            int slashIdx = remainder.indexOf('/');
            String authority;
            if (slashIdx >= 0) {
                authority = remainder.substring(0, slashIdx);
                path = remainder.substring(slashIdx + 1);
            } else {
                authority = remainder;
            }

            String username = null;
            String password = null;
            String hostPort = authority;
            int atIdx = authority.lastIndexOf('@');
            if (atIdx >= 0) {
                String userInfo = authority.substring(0, atIdx);
                hostPort = authority.substring(atIdx + 1);
                int colonIdx = userInfo.indexOf(':');
                if (colonIdx >= 0) {
                    username = decodeIfEncoded(userInfo.substring(0, colonIdx));
                    password = decodeIfEncoded(userInfo.substring(colonIdx + 1));
                } else {
                    username = decodeIfEncoded(userInfo);
                }
            }

            String host = hostPort.contains(":") ? hostPort.substring(0, hostPort.indexOf(':')) : hostPort;
            String baseJdbc = "jdbc:mysql://" + hostPort + "/" + path + (query.isEmpty() ? "" : "?" + query);
            String finalJdbc = ensureQueryDefaults(baseJdbc, host, fallbackSslMode);
            return new ResolvedDataSource(finalJdbc, username, password);
        }

        throw new IllegalArgumentException(
                "Unsupported DB_URL scheme. Expected 'mysql://' or 'jdbc:mysql://', got: " + maskUrl(trimmed));
    }

    private static String ensureQueryDefaults(String jdbcUrl, String host, String fallbackSslMode) {
        String base = jdbcUrl;
        Map<String, String> params = new LinkedHashMap<>();

        int qIdx = jdbcUrl.indexOf('?');
        if (qIdx >= 0) {
            base = jdbcUrl.substring(0, qIdx);
            String rawQuery = jdbcUrl.substring(qIdx + 1);
            if (!rawQuery.isBlank()) {
                for (String pair : rawQuery.split("&")) {
                    if (pair.isBlank()) continue;
                    int eq = pair.indexOf('=');
                    if (eq >= 0) {
                        params.put(pair.substring(0, eq), pair.substring(eq + 1));
                    } else {
                        params.put(pair, "");
                    }
                }
            }
        }

        boolean isTiDbCloud = host != null && host.toLowerCase().endsWith(".tidbcloud.com");
        params.putIfAbsent("useUnicode", "true");
        params.putIfAbsent("characterEncoding", "utf8");
        params.putIfAbsent("serverTimezone", "Asia/Ho_Chi_Minh");

        boolean hasSslConfig = params.containsKey("sslMode") || params.containsKey("useSSL");
        if (!hasSslConfig) {
            if (isTiDbCloud) {
                params.put("sslMode", "REQUIRED");
            } else if (fallbackSslMode != null && !fallbackSslMode.isBlank()) {
                params.put("sslMode", fallbackSslMode.trim());
            } else {
                params.put("sslMode", "DISABLED");
            }
        }

        if ("DISABLED".equalsIgnoreCase(params.get("sslMode"))) {
            params.putIfAbsent("allowPublicKeyRetrieval", "true");
        }

        String queryString = params.entrySet().stream()
                .map(e -> e.getValue().isEmpty() ? e.getKey() : e.getKey() + "=" + e.getValue())
                .collect(Collectors.joining("&"));
        return base + "?" + queryString;
    }

    private static String extractHostFromJdbc(String jdbcUrl) {
        int idx = jdbcUrl.indexOf("://");
        if (idx < 0) return "";
        String after = jdbcUrl.substring(idx + 3);
        int end = after.length();
        for (char sep : new char[]{'/', '?', ':'}) {
            int pos = after.indexOf(sep);
            if (pos >= 0 && pos < end) {
                end = pos;
            }
        }
        return after.substring(0, end);
    }

    private static String decodeIfEncoded(String value) {
        if (value == null || !value.contains("%")) {
            return value;
        }
        try {
            return URLDecoder.decode(value, StandardCharsets.UTF_8);
        } catch (IllegalArgumentException ex) {
            return value;
        }
    }

    private static String maskUrl(String rawUrl) {
        int schemeIdx = rawUrl.indexOf("://");
        int atIdx = rawUrl.lastIndexOf('@');
        if (schemeIdx >= 0 && atIdx > schemeIdx) {
            return rawUrl.substring(0, schemeIdx + 3) + "***@" + rawUrl.substring(atIdx + 1);
        }
        return rawUrl;
    }
}
