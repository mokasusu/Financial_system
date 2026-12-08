package com.financial.common.exception;

import com.financial.modules.billing.enums.UsageFeature;
import lombok.Getter;

/** Raised when a user has no remaining subscription quota, trial or purchased credits for a feature. */
@Getter
public class QuotaExceededException extends RuntimeException {

    private final String errorCode = "QUOTA_EXCEEDED";
    private final UsageFeature feature;

    public QuotaExceededException(UsageFeature feature, String message) {
        super(message);
        this.feature = feature;
    }
}