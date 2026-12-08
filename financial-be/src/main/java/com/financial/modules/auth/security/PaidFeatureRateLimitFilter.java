package com.financial.modules.auth.security;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Per-user sliding-window rate limiter on expensive paid endpoints (OCR upload/extract, AI generate).
 * Prevents accidental double-clicks and burst abuse before hitting external OCR/LLM providers.
 */
@Component
public class PaidFeatureRateLimitFilter extends OncePerRequestFilter {

    private static final long WINDOW_MS = 60_000L;

    private final int maxRequestsPerMinute;
    private final ConcurrentHashMap<String, Deque<Long>> buckets = new ConcurrentHashMap<>();

    public PaidFeatureRateLimitFilter(
            @Value("${app.rate-limit.paid-per-minute:12}") int maxRequestsPerMinute) {
        this.maxRequestsPerMinute = maxRequestsPerMinute;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        String bucket = resolveBucket(request);
        if (bucket == null || maxRequestsPerMinute <= 0) {
            filterChain.doFilter(request, response);
            return;
        }

        String actor = resolveActor(request);
        String key = actor + ":" + bucket;
        long now = System.currentTimeMillis();

        if (!tryAcquire(key, now)) {
            response.setStatus(HttpStatus.TOO_MANY_REQUESTS.value());
            response.setCharacterEncoding(StandardCharsets.UTF_8.name());
            response.setContentType(MediaType.APPLICATION_JSON_VALUE);
            response.getWriter().write(
                    "{\"success\":false,\"errorCode\":\"RATE_LIMIT_EXCEEDED\","
                            + "\"message\":\"Bạn thao tác quá nhanh. Vui lòng thử lại sau ít phút.\"}"
            );
            return;
        }

        filterChain.doFilter(request, response);
    }

    boolean tryAcquire(String key, long nowMs) {
        Deque<Long> timestamps = buckets.computeIfAbsent(key, k -> new ArrayDeque<>());
        synchronized (timestamps) {
            while (!timestamps.isEmpty() && nowMs - timestamps.peekFirst() >= WINDOW_MS) {
                timestamps.pollFirst();
            }
            if (timestamps.size() >= maxRequestsPerMinute) {
                return false;
            }
            timestamps.addLast(nowMs);
            return true;
        }
    }

    private String resolveBucket(HttpServletRequest request) {
        if (!"POST".equalsIgnoreCase(request.getMethod())) {
            return null;
        }
        String path = request.getRequestURI();
        if (path == null) {
            return null;
        }
        if (path.equals("/api/financial-statements/upload") || path.matches("^/api/financial-statements/\\d+/extract$")) {
            return "OCR";
        }
        if (path.matches("^/api/ai-analyses/(assessments|statements)/\\d+/generate$")) {
            return "AI";
        }
        return null;
    }

    private String resolveActor(HttpServletRequest request) {
        Authentication auth = SecurityContextHolder.getContext().getAuthentication();
        if (auth != null && auth.getPrincipal() instanceof UserPrincipal principal && principal.getId() != null) {
            return "u" + principal.getId();
        }
        return "ip:" + request.getRemoteAddr();
    }
}