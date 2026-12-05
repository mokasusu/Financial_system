package com.financial.common.exception;

import lombok.Getter;

@Getter
public class InvalidIndustryThresholdException extends RuntimeException {

    public static final String ERROR_CODE = "INVALID_INDUSTRY_THRESHOLD";
    private final String errorCode;

    public InvalidIndustryThresholdException(String message) {
        super(message);
        this.errorCode = ERROR_CODE;
    }
}
