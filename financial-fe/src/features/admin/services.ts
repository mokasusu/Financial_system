import { apiClient } from "@/lib/api-client";
import type { ApiResponse, PageResponse } from "@/types/api";
import type { UserRole, UserStatus } from "@/features/auth/types";
import type {
  AdjustCreditsPayload,
  AdminCreditPack,
  AdminOrder,
  AdminPlan,
  AdminRevenueSummary,
  AdminUser,
  AdminUserDetail,
  CreditPackUpsertPayload,
  PlanUpsertPayload,
} from "./types";

async function unwrap<T>(promise: Promise<{ data: ApiResponse<T> }>, fallback: string): Promise<T> {
  const res = await promise;
  if (res.data.data === undefined || res.data.data === null) {
    throw new Error(res.data.message || fallback);
  }
  return res.data.data;
}

export const adminService = {
  listPlans: () => unwrap(apiClient.get<ApiResponse<AdminPlan[]>>("/api/admin/plans"), "Không tải được gói cước"),
  createPlan: (payload: PlanUpsertPayload) =>
    unwrap(apiClient.post<ApiResponse<AdminPlan>>("/api/admin/plans", payload), "Không tạo được gói cước"),
  updatePlan: (id: number, payload: PlanUpsertPayload) =>
    unwrap(apiClient.put<ApiResponse<AdminPlan>>(`/api/admin/plans/${id}`, payload), "Không cập nhật được gói cước"),
  setPlanActive: (id: number, active: boolean) =>
    unwrap(
      apiClient.patch<ApiResponse<AdminPlan>>(`/api/admin/plans/${id}/active`, null, { params: { active } }),
      "Không đổi được trạng thái gói"
    ),

  listPacks: () =>
    unwrap(apiClient.get<ApiResponse<AdminCreditPack[]>>("/api/admin/credit-packs"), "Không tải được gói lượt"),
  createPack: (payload: CreditPackUpsertPayload) =>
    unwrap(apiClient.post<ApiResponse<AdminCreditPack>>("/api/admin/credit-packs", payload), "Không tạo được gói lượt"),
  updatePack: (id: number, payload: CreditPackUpsertPayload) =>
    unwrap(
      apiClient.put<ApiResponse<AdminCreditPack>>(`/api/admin/credit-packs/${id}`, payload),
      "Không cập nhật được gói lượt"
    ),
  setPackActive: (id: number, active: boolean) =>
    unwrap(
      apiClient.patch<ApiResponse<AdminCreditPack>>(`/api/admin/credit-packs/${id}/active`, null, {
        params: { active },
      }),
      "Không đổi được trạng thái gói lượt"
    ),

  listUsers: (q: string, page: number, size = 20) =>
    unwrap(
      apiClient.get<ApiResponse<PageResponse<AdminUser>>>("/api/admin/users", { params: { q, page, size } }),
      "Không tải được danh sách người dùng"
    ),
  getUser: (id: number) =>
    unwrap(apiClient.get<ApiResponse<AdminUserDetail>>(`/api/admin/users/${id}`), "Không tải được người dùng"),
  updateRole: (id: number, role: UserRole) =>
    unwrap(apiClient.patch<ApiResponse<AdminUser>>(`/api/admin/users/${id}/role`, { role }), "Không đổi được quyền"),
  updateStatus: (id: number, status: UserStatus) =>
    unwrap(
      apiClient.patch<ApiResponse<AdminUser>>(`/api/admin/users/${id}/status`, { status }),
      "Không đổi được trạng thái"
    ),
  assignPlan: (id: number, planId: number) =>
    unwrap(
      apiClient.post<ApiResponse<AdminUser>>(`/api/admin/users/${id}/subscription`, { planId }),
      "Không gán được gói"
    ),
  cancelSubscription: (id: number) =>
    unwrap(apiClient.delete<ApiResponse<AdminUser>>(`/api/admin/users/${id}/subscription`), "Không hủy được gói"),
  getRevenueSummary: (params: { mockFilter: string; from?: string; to?: string }) =>
    unwrap(
      apiClient.get<ApiResponse<AdminRevenueSummary>>("/api/admin/revenue/summary", { params }),
      "Không tải được thống kê doanh thu"
    ),
  listRevenueOrders: (params: { status?: string; mockFilter: string; page: number; size?: number }) =>
    unwrap(
      apiClient.get<ApiResponse<PageResponse<AdminOrder>>>("/api/admin/revenue/orders", { params }),
      "Không tải được danh sách giao dịch"
    ),
  exportRevenueCsv: async (params: { status?: string; mockFilter: string }): Promise<Blob> => {
    const res = await apiClient.get<Blob>("/api/admin/revenue/orders/export", {
      params,
      responseType: "blob",
    });
    return res.data;
  },

  adjustCredits: (id: number, payload: AdjustCreditsPayload) =>
    unwrap(
      apiClient.post<ApiResponse<AdminUser>>(`/api/admin/users/${id}/credits`, payload),
      "Không điều chỉnh được lượt"
    ),
};