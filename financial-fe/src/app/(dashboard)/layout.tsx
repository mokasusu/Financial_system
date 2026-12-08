"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/stores/auth-store";
import { useLoanApplicationStore } from "@/stores/loan-application-store";
import { authService } from "@/features/auth/services";
import { loanApplicationService } from "@/features/loan-applications/services";
import { Sidebar } from "@/components/layout/sidebar";
import { TopHeader } from "@/components/layout/top-header";
import { UsageBadge } from "@/features/billing/components/usage-badge";
import { QuotaExceededModal } from "@/features/billing/components/quota-exceeded-modal";
import { StatementCompareDrawer } from "@/features/statements/components/statement-compare-drawer";
import { Loader2 } from "lucide-react";

interface DashboardLayoutProps {
  children: ReactNode;
}

export default function DashboardLayout({ children }: DashboardLayoutProps) {
  const router = useRouter();
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const setLoanApplications = useLoanApplicationStore((state) => state.setLoanApplications);
  const setUser = useAuthStore((state) => state.setUser);

  const [isInitializing, setIsInitializing] = useState(true);

  useEffect(() => {
    if (!isAuthenticated) {
      router.push("/login");
      return;
    }

    // Sessions created before roles existed have no role stored; refresh the profile once.
    authService.getCurrentUser().then(setUser).catch(() => undefined);

    const initWorkspace = async () => {
      try {
        const page = await loanApplicationService.list({ page: 0, size: 100 });
        setLoanApplications(page.items);
      } catch {
        // Allow entering workspace even if empty or offline
      } finally {
        setIsInitializing(false);
      }
    };

    initWorkspace();
  }, [isAuthenticated, router, setLoanApplications, setUser]);

  if (isInitializing) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <div className="flex flex-col items-center gap-3">
          <Loader2 className="h-8 w-8 animate-spin text-[#006c49]" />
          <p className="text-sm font-medium text-slate-600">
            Đang khởi tạo không gian thẩm định tín dụng...
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex bg-slate-50/60 antialiased">
      <div className="print:hidden">
        <Sidebar />
      </div>
      <div className="flex-1 flex flex-col min-w-0">
        <TopHeader />
        <UsageBadge />
        <main className="flex-1 p-6 print:p-0 overflow-y-auto">{children}</main>
      </div>
      <StatementCompareDrawer />
      <QuotaExceededModal />
    </div>
  );
}
