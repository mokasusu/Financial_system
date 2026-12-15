"use client";

import { useEffect } from "react";
import { usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useLoanApplicationStore } from "@/stores/loan-application-store";
import { useStatementStore } from "@/stores/statement-store";
import { loanApplicationService } from "@/features/loan-applications/services";
import { statementService } from "@/features/statements/services";
import { useIsAdmin } from "@/features/auth/roles";
import {
  Building2,
  FileSpreadsheet,
  SlidersHorizontal,
  FileText,
} from "lucide-react";

function resolvePageHeaderMeta(pathname: string, isAdmin: boolean) {
  if (pathname.startsWith("/loan-applications")) {
    return {
      title: "Hồ sơ Yêu cầu Vay vốn",
      subtitle: "Quản lý thông tin doanh nghiệp, đề nghị cấp tín dụng và danh sách BCTC",
      icon: Building2,
    };
  }
  if (pathname.startsWith("/billing")) {
    return {
      title: "Gói cước & Thanh toán",
      subtitle: "Quản lý gói tháng/năm, mua lượt lẻ OCR / AI / Xuất tờ trình và lịch sử giao dịch",
      icon: FileText,
    };
  }
  if (pathname.startsWith("/admin")) {
    return {
      title: "Quản trị hệ thống",
      subtitle: "Quản lý gói cước, doanh thu và quyền truy cập người dùng",
      icon: SlidersHorizontal,
    };
  }
  if (pathname.startsWith("/settings")) {
    return {
      title: "Ngưỡng chỉ số ngành",
      subtitle: isAdmin
        ? "Thiết lập mốc đánh giá 14 chỉ số tài chính theo nhóm ngành kinh doanh"
        : "Tra cứu mốc đánh giá 14 chỉ số tài chính theo nhóm ngành kinh doanh",
      icon: SlidersHorizontal,
    };
  }
  if (pathname === "/statements/pipeline") {
    return {
      title: "Tải lên Báo cáo Tài chính",
      subtitle: "Số hóa tài liệu BCTC qua quy trình bóc tách OCR và thẩm định 4 bước",
      icon: FileSpreadsheet,
    };
  }
  if (pathname.startsWith("/statements/") && pathname.includes("/analysis")) {
    return {
      title: "Phân tích Báo cáo Tài chính",
      subtitle: "Rà soát số liệu trích xuất, tính toán tỷ số và tổng hợp nhận định",
      icon: FileSpreadsheet,
    };
  }
  if (pathname.startsWith("/statements")) {
    return {
      title: "Danh sách Báo cáo Tài chính",
      subtitle: "Quản lý các kỳ BCTC thuộc hồ sơ vay vốn đang theo dõi",
      icon: FileText,
    };
  }
  return {
    title: "Không gian Thẩm định Tài chính",
    subtitle: "Hệ thống phân tích sức khỏe tài chính doanh nghiệp",
    icon: Building2,
  };
}

export function TopHeader() {
  const pathname = usePathname();
  const isAdmin = useIsAdmin();
  const isDashboard = pathname === "/dashboard";

  const loanApplications = useLoanApplicationStore((state) => state.loanApplications);
  const activeLoanId = useLoanApplicationStore((state) => state.activeLoanApplicationId);
  const activeLoan = useLoanApplicationStore((state) => state.activeLoanApplication);
  const setLoanApplications = useLoanApplicationStore((state) => state.setLoanApplications);
  const setActiveLoanId = useLoanApplicationStore((state) => state.setActiveLoanApplicationId);

  const setStatements = useStatementStore((state) => state.setStatements);
  const setActiveStatementId = useStatementStore((state) => state.setActiveStatementId);

  const { data: loansPage } = useQuery({
    queryKey: ["loan-applications-header"],
    queryFn: () => loanApplicationService.list({ page: 0, size: 100 }),
    staleTime: 20 * 1000,
  });

  useEffect(() => {
    if (loansPage?.items) {
      setLoanApplications(loansPage.items);
    }
  }, [loansPage, setLoanApplications]);

  const { data: statementsData } = useQuery({
    queryKey: ["financial-statements", activeLoanId],
    queryFn: () => statementService.listStatements(0, 50, activeLoanId, true),
    enabled: Boolean(activeLoanId),
    staleTime: 15 * 1000,
  });

  useEffect(() => {
    if (!activeLoanId) {
      setStatements([]);
      return;
    }
    if (statementsData?.items) {
      setStatements(statementsData.items);
    }
  }, [activeLoanId, statementsData, setStatements]);

  const handleLoanChange = (newIdStr: string) => {
    const nextId = newIdStr ? Number(newIdStr) : null;
    setActiveStatementId(null);
    setActiveLoanId(nextId);
  };

  // Chế độ 1: Tại trang /dashboard — Chỉ hiển thị duy nhất Dropdown chọn Hồ sơ đang theo dõi
  if (isDashboard) {
    return (
      <header className="h-16 bg-white border-b border-slate-200 px-4 sm:px-6 flex items-center sticky top-0 z-10 print:hidden">
        <div className="flex items-center gap-3 min-w-0 w-full max-w-xl">
          <div className="h-9 w-9 rounded-lg bg-[#006c49]/10 text-[#006c49] flex items-center justify-center shrink-0 border border-[#006c49]/20">
            <Building2 className="h-4 w-4" />
          </div>

          {loanApplications.length > 0 ? (
            <div className="min-w-0 flex-1">
              <select
                value={activeLoanId ?? ""}
                onChange={(e) => handleLoanChange(e.target.value)}
                className="w-full bg-transparent text-sm font-bold text-slate-900 focus:outline-none cursor-pointer truncate"
                title="Chọn Hồ sơ Yêu cầu Vay vốn đang theo dõi"
              >
                {loanApplications.map((loan) => (
                  <option key={loan.id} value={loan.id}>
                    {loan.companyName} — [{loan.applicationCode}]
                  </option>
                ))}
              </select>

              {activeLoan && (
                <div className="flex items-center gap-2 text-[11px] text-slate-500 truncate mt-0.5">
                  <span>
                    MST:{" "}
                    <strong className="font-mono text-xs font-bold text-slate-800">
                      {activeLoan.taxCode || "Chưa có dữ liệu"}
                    </strong>
                  </span>
                  <span className="text-slate-300">•</span>
                  <span className="truncate">
                    Ngành:{" "}
                    <strong className="text-xs font-bold text-[#006c49]">
                      {activeLoan.industryGroupName}
                    </strong>
                  </span>
                </div>
              )}
            </div>
          ) : (
            <div className="flex flex-col">
              <span className="text-xs font-bold text-slate-700">
                Chưa có Hồ sơ Yêu cầu Vay vốn
              </span>
              <span className="text-[11px] text-slate-400">
                Khởi tạo hồ sơ vay để bắt đầu theo dõi sức khỏe tài chính
              </span>
            </div>
          )}
        </div>
      </header>
    );
  }

  // Chế độ 2: Tại các trang khác — Hiển thị Tiêu đề & Mô tả ngắn của trang đó (không button)
  const meta = resolvePageHeaderMeta(pathname, isAdmin);
  const PageIcon = meta.icon;

  return (
    <header className="h-16 bg-white border-b border-slate-200 px-4 sm:px-6 flex items-center sticky top-0 z-10 print:hidden">
      <div className="flex items-center gap-3 min-w-0">
        <div className="h-9 w-9 rounded-lg bg-[#006c49]/10 text-[#006c49] flex items-center justify-center shrink-0 border border-[#006c49]/20">
          <PageIcon className="h-4 w-4" />
        </div>
        <div className="min-w-0">
          <h1 className="text-sm sm:text-base font-bold text-slate-900 truncate">
            {meta.title}
          </h1>
          <p className="text-[11px] text-slate-500 truncate">{meta.subtitle}</p>
        </div>
      </div>
    </header>
  );
}
