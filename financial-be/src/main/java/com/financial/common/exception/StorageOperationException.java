package com.financial.common.exception;

import lombok.Getter;

@Getter
public class StorageOperationException extends RuntimeException {

    public static final String ERROR_CODE = "STORAGE_OPERATION_FAILED";
    private final String errorCode;

    public StorageOperationException(String message) {
        super(message);
        this.errorCode = ERROR_CODE;
    }

    public StorageOperationException(String message, Throwable cause) {
        super(message, cause);
        this.errorCode = ERROR_CODE;
    }
}
