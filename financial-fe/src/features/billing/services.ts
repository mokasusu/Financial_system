import { apiClient } from "@/lib/api-client";
import type { ApiResponse, PageResponse } from "@/types/api";
import type {
  BillingSummary,
  OrderItemType,
  PaymentOrder,
  PricingCatalog,
  UserUsageLog,
} from "./types";

export const billingService = {
  getMySummary: async (): Promise<BillingSummary> => {
    const res = await apiClient.get<ApiResponse<BillingSummary>>("/api/billing/me");
    if (!res.data.data) throw new Error("Không thể tải thông tin lượt sử dụng");
    return res.data.data;
  },

  getCatalog: async (): Promise<PricingCatalog> => {
    const res = await apiClient.get<ApiResponse<PricingCatalog>>("/api/billing/plans");
    if (!res.data.data) throw new Error("Không thể tải bảng giá");
    return res.data.data;
  },

  createOrder: async (itemType: OrderItemType, itemId: number): Promise<PaymentOrder> => {
    const res = await apiClient.post<ApiResponse<PaymentOrder>>("/api/billing/orders", {
      itemType,
      itemId,
    });
    if (!res.data.data) throw new Error(res.data.message || "Không thể tạo đơn thanh toán");
    return res.data.data;
  },

  getOrder: async (orderId: number): Promise<PaymentOrder> => {
    const res = await apiClient.get<ApiResponse<PaymentOrder>>(`/api/billing/orders/${orderId}`);
    if (!res.data.data) throw new Error("Không tìm thấy đơn thanh toán");
    return res.data.data;
  },

  listOrders: async (page = 0, size = 20): Promise<PageResponse<PaymentOrder>> => {
    const res = await apiClient.get<ApiResponse<PageResponse<PaymentOrder>>>("/api/billing/orders", {
      params: { page, size },
    });
    if (!res.data.data) throw new Error("Không thể tải lịch sử giao dịch");
    return res.data.data;
  },

  mockPay: async (orderId: number, success = true): Promise<PaymentOrder> => {
    const res = await apiClient.post<ApiResponse<PaymentOrder>>(
      `/api/billing/orders/${orderId}/mock-pay`,
      { success }
    );
    if (!res.data.data) throw new Error(res.data.message || "Thanh toán thất bại");
    return res.data.data;
  },

  listUsage: async (page = 0, size = 20): Promise<PageResponse<UserUsageLog>> => {
    const res = await apiClient.get<ApiResponse<PageResponse<UserUsageLog>>>("/api/billing/usage", {
      params: { page, size },
    });
    if (!res.data.data) throw new Error("Không thể tải lịch sử sử dụng");
    return res.data.data;
  },
};