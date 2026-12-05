package com.financial.common.exception;

import lombok.Getter;

@Getter
public class DuplicateIndustryGroupException extends RuntimeException {

    public static final String ERROR_CODE = "DUPLICATE_INDUSTRY_GROUP";
    private final String errorCode;

    public DuplicateIndustryGroupException(String message) {
        super(message);
        this.errorCode = ERROR_CODE;
    }
}
