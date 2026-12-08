import { useAuthStore } from "@/stores/auth-store";

export const MANUAL_ENTRY_CONTENT_TYPE = "application/x-manual-entry";

export function useIsAdmin(): boolean {
  return useAuthStore((state) => state.user?.role === "ADMIN");
}
