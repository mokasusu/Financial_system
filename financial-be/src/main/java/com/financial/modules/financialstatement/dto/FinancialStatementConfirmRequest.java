package com.financial.modules.financialstatement.dto;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.LocalDate;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class FinancialStatementConfirmRequest {

    @Min(value = 1990, message = "Năm tài chính phải từ 1990 trở lên")
    @Max(value = 2100, message = "Năm tài chính không hợp lệ")
    private Integer fiscalYear;

    @Size(max = 100, message = "Kỳ báo cáo tối đa 100 ký tự")
    private String period;

    private LocalDate asOfDate;

    @Size(max = 100, message = "Nhãn kỳ hiện tại tối đa 100 ký tự")
    private String currentPeriodLabel;

    @Size(max = 100, message = "Nhãn kỳ trước tối đa 100 ký tự")
    private String previousPeriodLabel;
}
