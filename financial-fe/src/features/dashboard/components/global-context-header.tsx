"use client";

import Link from "next/link";
import { useStatementStore } from "@/stores/statement-store";
import { useLoanApplicationStore } from "@/stores/loan-application-store";
import { isStatementConfirmed } from "@/features/statements/status";
import type { DashboardContext } from "../types";
import { Plus } from "lucide-react";

interface GlobalContextHeaderProps {
  context: DashboardContext;
}

export function GlobalContextHeader({ context }: GlobalContextHeaderProps) {
  const statements = useStatementStore((state) => state.statements);
  const activeLoan = useLoanApplicationStore(
    (state) => state.activeLoanApplication
  );

  const requestedAmount =
    activeLoan?.requestedAmount !== null &&
      activeLoan?.requestedAmount !== undefined
      ? `${new Intl.NumberFormat("vi-VN", {
        maximumFractionDigits: 0,
      }).format(activeLoan.requestedAmount)} VND`
      : "Chưa có dữ liệu";

  const confirmedStatements = statements.filter(isStatementConfirmed).length;

  const hasRequestedAmount =
    activeLoan?.requestedAmount !== null &&
    activeLoan?.requestedAmount !== undefined;

  const detailItems: {
    label: string;
    value: string;
    isPlaceholder?: boolean;
    isHighlight?: boolean;
    isMono?: boolean;
  }[] = [
    {
      label: "Mã hồ sơ",
      value: context.loanApplicationCode || "Chưa có dữ liệu",
      isPlaceholder: !context.loanApplicationCode,
      isMono: Boolean(context.loanApplicationCode),
    },
    {
      label: "Ngành nghề",
      value: context.industryGroupName || "Chưa có dữ liệu",
      isPlaceholder: !context.industryGroupName,
    },
    {
      label: "Số tiền đề nghị",
      value: requestedAmount,
      isPlaceholder: !hasRequestedAmount,
      isHighlight: hasRequestedAmount,
    },
    {
      label: "Mục đích vay",
      value: activeLoan?.loanPurpose || "Chưa có dữ liệu",
      isPlaceholder: !activeLoan?.loanPurpose,
    },
    {
      label: "Báo cáo tài chính",
      value: `${statements.length} phiên · ${confirmedStatements} đã xác nhận`,
    },
  ];

  return (
    <header className="h-full overflow-hidden rounded-lg border border-slate-200 bg-white">
      <div className="flex items-center justify-between gap-3 border-b border-slate-200 px-4 py-3">
        <h2 className="text-sm font-bold text-slate-900">Thông tin hồ sơ</h2>
        <Link
          href="/statements/pipeline"
          className="inline-flex shrink-0 items-center gap-1.5 rounded-md bg-[#006c49] px-3 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#00563a] active:translate-y-px"
        >
          <Plus className="h-3.5 w-3.5" />
          <span>Thêm BCTC</span>
        </Link>
      </div>

      <div className="border-b border-slate-100 px-4 py-3">
        <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
          Người vay
        </p>
        <p className="mt-1 truncate text-base font-bold tracking-tight text-slate-900" title={context.companyName}>
          {context.companyName}
        </p>
        <p className="mt-1 text-xs text-slate-500">
          Mã số thuế:{" "}
          <span className="font-mono font-semibold text-slate-700">
            {context.taxCode}
          </span>
        </p>
      </div>

      <dl className="divide-y divide-slate-100 px-4">
        {detailItems.map((item) => (
          <div key={item.label} className="flex flex-col gap-1 py-3">
            <dt className="text-[10px] font-medium uppercase tracking-wider text-slate-500">
              {item.label}
            </dt>
            <dd
              className={`truncate text-sm sm:text-[15px] ${item.isPlaceholder
                  ? "font-medium text-slate-400"
                  : item.isHighlight
                    ? "font-extrabold text-[#006c49] tabular-nums"
                    : `font-bold text-slate-900 ${item.isMono ? "font-mono" : ""}`
                }`}
              title={item.value}
            >
              {item.value}
            </dd>
          </div>
        ))}
      </dl>
    </header>
  );
}
