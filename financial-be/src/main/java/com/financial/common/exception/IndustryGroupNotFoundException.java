package com.financial.common.exception;

import lombok.Getter;

@Getter
public class IndustryGroupNotFoundException extends RuntimeException {

    public static final String ERROR_CODE = "INDUSTRY_GROUP_NOT_FOUND";
    private final String errorCode;

    public IndustryGroupNotFoundException(String message) {
        super(message);
        this.errorCode = ERROR_CODE;
    }

    public IndustryGroupNotFoundException(Long id) {
        super("Không tìm thấy nhóm ngành kinh doanh với ID: " + id);
        this.errorCode = ERROR_CODE;
    }
}
