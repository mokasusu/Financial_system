package com.financial.common.exception;

import lombok.Getter;

@Getter
public class LoanApplicationNotFoundException extends RuntimeException {

    public static final String ERROR_CODE = "LOAN_APPLICATION_NOT_FOUND";
    private final String errorCode;

    public LoanApplicationNotFoundException(String message) {
        super(message);
        this.errorCode = ERROR_CODE;
    }

    public LoanApplicationNotFoundException(Long id) {
        super("Không tìm thấy hồ sơ yêu cầu vay vốn với ID: " + id);
        this.errorCode = ERROR_CODE;
    }
}
