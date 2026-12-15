package com.financial.modules.industry;

import com.financial.modules.industry.controller.IndustryController;
import com.financial.modules.industry.dto.IndustryGroupRequest;
import com.financial.modules.industry.dto.IndustryGroupResponse;
import com.financial.modules.industry.dto.IndustryGroupUpdateRequest;
import com.financial.modules.industry.dto.IndustryThresholdBulkUpdateRequest;
import com.financial.modules.industry.service.IndustryService;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import java.math.BigDecimal;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

@SpringJUnitConfig(classes = IndustryControllerSecurityTest.TestConfig.class)
class IndustryControllerSecurityTest {

    @Configuration
    @EnableMethodSecurity
    static class TestConfig {
        @Bean
        IndustryService industryService() {
            return mock(IndustryService.class);
        }

        @Bean
        IndustryController industryController(IndustryService industryService) {
            return new IndustryController(industryService);
        }
    }

    @Autowired
    private IndustryController industryController;

    @Autowired
    private IndustryService industryService;

    private IndustryThresholdBulkUpdateRequest sampleThresholdUpdate() {
        return IndustryThresholdBulkUpdateRequest.builder()
                .thresholds(List.of(
                        IndustryThresholdBulkUpdateRequest.ThresholdItemUpdate.builder()
                                .ratioCode("CURRENT_RATIO")
                                .safeThreshold(new BigDecimal("1.50"))
                                .warningThreshold(new BigDecimal("1.00"))
                                .industryBenchmark(new BigDecimal("1.50"))
                                .build()
                ))
                .build();
    }

    @Test
    @WithMockUser(roles = "USER")
    @DisplayName("USER can read industry groups and thresholds")
    void userCanReadGroupsAndThresholds() {
        when(industryService.getAllGroups(false)).thenReturn(List.of());
        when(industryService.getGroupById(1L)).thenReturn(IndustryGroupResponse.builder().id(1L).build());
        when(industryService.getThresholdsByGroupId(1L)).thenReturn(List.of());

        assertThat(industryController.getAllGroups(false).getStatusCode().value()).isEqualTo(200);
        assertThat(industryController.getGroupById(1L).getStatusCode().value()).isEqualTo(200);
        assertThat(industryController.getThresholds(1L).getStatusCode().value()).isEqualTo(200);
    }

    @Test
    @WithMockUser(roles = "USER")
    @DisplayName("USER is denied creating, updating, or resetting industry groups and thresholds")
    void userCannotModifyGroupsOrThresholds() {
        IndustryGroupRequest createReq = IndustryGroupRequest.builder()
                .groupCode("NEW_IND")
                .groupName("New Industry")
                .build();
        IndustryGroupUpdateRequest updateReq = IndustryGroupUpdateRequest.builder()
                .groupName("Updated Industry")
                .build();

        assertThatThrownBy(() -> industryController.createGroup(createReq))
                .isInstanceOf(AccessDeniedException.class);
        assertThatThrownBy(() -> industryController.updateGroup(1L, updateReq))
                .isInstanceOf(AccessDeniedException.class);
        assertThatThrownBy(() -> industryController.bulkUpdateThresholds(1L, sampleThresholdUpdate()))
                .isInstanceOf(AccessDeniedException.class);
        assertThatThrownBy(() -> industryController.resetThresholds(1L))
                .isInstanceOf(AccessDeniedException.class);
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    @DisplayName("ADMIN can create, update, and reset industry groups and thresholds")
    void adminCanModifyGroupsOrThresholds() {
        IndustryGroupRequest createReq = IndustryGroupRequest.builder()
                .groupCode("NEW_IND")
                .groupName("New Industry")
                .build();
        IndustryGroupUpdateRequest updateReq = IndustryGroupUpdateRequest.builder()
                .groupName("Updated Industry")
                .build();

        when(industryService.createGroup(any())).thenReturn(IndustryGroupResponse.builder().id(2L).build());
        when(industryService.updateGroup(eq(1L), any())).thenReturn(IndustryGroupResponse.builder().id(1L).build());
        when(industryService.bulkUpdateThresholds(eq(1L), any())).thenReturn(List.of());
        when(industryService.resetThresholdsToPreset(1L)).thenReturn(List.of());

        assertThat(industryController.createGroup(createReq).getStatusCode().value()).isEqualTo(201);
        assertThat(industryController.updateGroup(1L, updateReq).getStatusCode().value()).isEqualTo(200);
        assertThat(industryController.bulkUpdateThresholds(1L, sampleThresholdUpdate()).getStatusCode().value()).isEqualTo(200);
        assertThat(industryController.resetThresholds(1L).getStatusCode().value()).isEqualTo(200);
    }
}
