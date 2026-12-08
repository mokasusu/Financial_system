package com.financial.modules.auth.security;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class PaidFeatureRateLimitFilterTest {

    @Test
    void blocksRequestsExceedingPerMinuteLimitAndAllowsOtherPaths() throws Exception {
        PaidFeatureRateLimitFilter filter = new PaidFeatureRateLimitFilter(2);

        for (int i = 0; i < 2; i++) {
            MockHttpServletRequest req = new MockHttpServletRequest("POST", "/api/financial-statements/upload");
            req.setRemoteAddr("127.0.0.1");
            MockHttpServletResponse res = new MockHttpServletResponse();
            filter.doFilter(req, res, new MockFilterChain());
            assertEquals(200, res.getStatus());
        }

        MockHttpServletRequest blockedReq = new MockHttpServletRequest("POST", "/api/financial-statements/upload");
        blockedReq.setRemoteAddr("127.0.0.1");
        MockHttpServletResponse blockedRes = new MockHttpServletResponse();
        filter.doFilter(blockedReq, blockedRes, new MockFilterChain());
        assertEquals(429, blockedRes.getStatus());
        assertTrue(blockedRes.getContentAsString().contains("RATE_LIMIT_EXCEEDED"));

        // Manual entry is free and not rate-limited by paid filter
        MockHttpServletRequest manualReq = new MockHttpServletRequest("POST", "/api/financial-statements/manual");
        manualReq.setRemoteAddr("127.0.0.1");
        MockHttpServletResponse manualRes = new MockHttpServletResponse();
        filter.doFilter(manualReq, manualRes, new MockFilterChain());
        assertEquals(200, manualRes.getStatus());
    }
}