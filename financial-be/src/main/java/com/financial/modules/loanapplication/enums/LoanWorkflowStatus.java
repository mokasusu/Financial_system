package com.financial.modules.loanapplication.enums;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Getter;

@Getter
@Schema(description = "Tiến độ xử lý dữ liệu phân tích của hồ sơ yêu cầu vay vốn (không bao gồm quyết định phê duyệt/từ chối)")
public enum LoanWorkflowStatus {
    DRAFT("Khởi tạo hồ sơ"),
    ANALYZING("Đang phân tích BCTC"),
    READY_FOR_PROPOSAL("Hoàn tất phân tích - Sẵn sàng xuất tờ trình");

    private final String displayName;

    LoanWorkflowStatus(String displayName) {
        this.displayName = displayName;
    }
}
