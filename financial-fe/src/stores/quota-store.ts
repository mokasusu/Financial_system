import { create } from "zustand";

export type UsageFeature = "OCR" | "AI" | "EXPORT";

interface QuotaState {
  isOpen: boolean;
  feature: UsageFeature | null;
  message: string | null;
  show: (feature: UsageFeature | null, message?: string | null) => void;
  close: () => void;
}

/** Drives the global "out of credits" dialog, opened by the API client on HTTP 402 QUOTA_EXCEEDED. */
export const useQuotaStore = create<QuotaState>()((set) => ({
  isOpen: false,
  feature: null,
  message: null,
  show: (feature, message = null) => set({ isOpen: true, feature, message }),
  close: () => set({ isOpen: false }),
}));