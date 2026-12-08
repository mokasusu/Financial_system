"use client";

import { useQuery } from "@tanstack/react-query";
import { useAuthStore } from "@/stores/auth-store";
import { billingService } from "./services";

export const BILLING_SUMMARY_KEY = ["billing", "me"] as const;

export function useBillingSummary() {
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  return useQuery({
    queryKey: BILLING_SUMMARY_KEY,
    queryFn: billingService.getMySummary,
    enabled: isAuthenticated,
    staleTime: 15 * 1000,
    refetchInterval: 30 * 1000,
    refetchOnWindowFocus: true,
  });
}