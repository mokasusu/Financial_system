"use client";

import { useEffect, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/stores/auth-store";

/** Client-side gate for admin pages. Real enforcement is the backend (`/api/admin/**` requires ROLE_ADMIN). */
export function AdminGuard({ children }: { children: ReactNode }) {
  const router = useRouter();
  const role = useAuthStore((state) => state.user?.role);

  useEffect(() => {
    if (role && role !== "ADMIN") {
      router.replace("/dashboard");
    }
  }, [role, router]);

  if (role !== "ADMIN") {
    return <div className="p-8 text-sm text-slate-500">Đang kiểm tra quyền truy cập...</div>;
  }
  return <>{children}</>;
}