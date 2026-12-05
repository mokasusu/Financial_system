import { apiClient } from "@/lib/api-client";
import type { ApiResponse } from "@/types/api";
import type {
  IndustryGroup,
  IndustryThreshold,
  IndustryGroupCreateRequest,
  IndustryGroupUpdateRequest,
  ThresholdItemUpdate,
} from "./types";

export const industryService = {
  getGroups: async (activeOnly: boolean = false): Promise<IndustryGroup[]> => {
    const res = await apiClient.get<ApiResponse<IndustryGroup[]>>("/api/industry-groups", {
      params: { activeOnly },
    });
    return res.data.data || [];
  },

  createGroup: async (payload: IndustryGroupCreateRequest): Promise<IndustryGroup> => {
    const res = await apiClient.post<ApiResponse<IndustryGroup>>("/api/industry-groups", payload);
    if (!res.data.data) {
      throw new Error(res.data.message || "Tạo nhóm ngành thất bại");
    }
    return res.data.data;
  },

  updateGroup: async (id: number, payload: IndustryGroupUpdateRequest): Promise<IndustryGroup> => {
    const res = await apiClient.put<ApiResponse<IndustryGroup>>(
      `/api/industry-groups/${id}`,
      payload
    );
    if (!res.data.data) {
      throw new Error(res.data.message || "Cập nhật nhóm ngành thất bại");
    }
    return res.data.data;
  },

  getThresholds: async (groupId: number): Promise<IndustryThreshold[]> => {
    const res = await apiClient.get<ApiResponse<IndustryThreshold[]>>(
      `/api/industry-groups/${groupId}/thresholds`
    );
    return res.data.data || [];
  },

  bulkUpdateThresholds: async (
    groupId: number,
    thresholds: ThresholdItemUpdate[]
  ): Promise<IndustryThreshold[]> => {
    const res = await apiClient.put<ApiResponse<IndustryThreshold[]>>(
      `/api/industry-groups/${groupId}/thresholds`,
      { thresholds }
    );
    return res.data.data || [];
  },

  resetThresholds: async (groupId: number): Promise<IndustryThreshold[]> => {
    const res = await apiClient.post<ApiResponse<IndustryThreshold[]>>(
      `/api/industry-groups/${groupId}/thresholds/reset`
    );
    return res.data.data || [];
  },
};
