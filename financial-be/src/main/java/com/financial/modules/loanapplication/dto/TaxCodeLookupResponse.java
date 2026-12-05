package com.financial.modules.loanapplication.dto;

import com.financial.modules.company.enums.CompanyType;
import io.swagger.v3.oas.annotations.media.Schema;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.LocalDate;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@Schema(description = "Thông tin gợi ý điền nhanh doanh nghiệp từ hồ sơ cũ cùng Mã số thuế")
public class TaxCodeLookupResponse {

    private boolean found;
    private String taxCode;
    private String companyName;
    private Long industryGroupId;
    private String industryGroupName;
    private CompanyType companyType;
    private String businessDetail;
    private LocalDate establishedDate;
    private String legalRepresentative;
    private String address;
    private String phone;
    private String email;
    private String website;
}
