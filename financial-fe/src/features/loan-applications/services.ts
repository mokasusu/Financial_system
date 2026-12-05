import { apiClient } from "@/lib/api-client";
import type { ApiResponse, PageResponse } from "@/types/api";
import type {
  LoanApplication,
  LoanApplicationRequest,
  LoanWorkflowStatus,
  TaxCodeLookupResponse,
  CreditProposalReport,
} from "./types";

export const loanApplicationService = {
  list: async (params?: {
    keyword?: string;
    industryGroupId?: number;
    status?: LoanWorkflowStatus;
    page?: number;
    size?: number;
  }): Promise<PageResponse<LoanApplication>> => {
    const res = await apiClient.get<ApiResponse<PageResponse<LoanApplication>>>(
      "/api/loan-applications",
      { params }
    );
    return (
      res.data.data || {
        items: [],
        pageNumber: 0,
        pageSize: 20,
        totalElements: 0,
        totalPages: 0,
        isFirst: true,
        isLast: true,
      }
    );
  },

  getById: async (id: number): Promise<LoanApplication> => {
    const res = await apiClient.get<ApiResponse<LoanApplication>>(
      `/api/loan-applications/${id}`
    );
    if (!res.data.data) {
      throw new Error("Không tìm thấy hồ sơ yêu cầu vay vốn");
    }
    return res.data.data;
  },

  create: async (payload: LoanApplicationRequest): Promise<LoanApplication> => {
    const res = await apiClient.post<ApiResponse<LoanApplication>>(
      "/api/loan-applications",
      payload
    );
    if (!res.data.data) {
      throw new Error(res.data.message || "Tạo hồ sơ vay vốn thất bại");
    }
    return res.data.data;
  },

  update: async (id: number, payload: LoanApplicationRequest): Promise<LoanApplication> => {
    const res = await apiClient.put<ApiResponse<LoanApplication>>(
      `/api/loan-applications/${id}`,
      payload
    );
    if (!res.data.data) {
      throw new Error(res.data.message || "Cập nhật hồ sơ vay vốn thất bại");
    }
    return res.data.data;
  },

  remove: async (id: number): Promise<void> => {
    await apiClient.delete<ApiResponse<void>>(`/api/loan-applications/${id}`);
  },

  lookupTaxCode: async (taxCode: string): Promise<TaxCodeLookupResponse> => {
    const res = await apiClient.get<ApiResponse<TaxCodeLookupResponse>>(
      "/api/loan-applications/lookup-tax-code",
      { params: { taxCode } }
    );
    return res.data.data || { found: false };
  },

  getCreditProposalReport: async (
    loanApplicationId: number,
    statementId?: number
  ): Promise<CreditProposalReport> => {
    const res = await apiClient.get<ApiResponse<CreditProposalReport>>(
      `/api/loan-applications/${loanApplicationId}/credit-proposal-report`,
      { params: statementId ? { statementId } : undefined }
    );
    if (!res.data.data) {
      throw new Error(res.data.message || "Không thể tổng hợp dữ liệu tờ trình cấp tín dụng");
    }
    return res.data.data;
  },
};
