package com.financial.modules.billing.dto;

public record MockPayRequest(Boolean success) {
    public boolean isSuccess() {
        return success == null || success;
    }
}