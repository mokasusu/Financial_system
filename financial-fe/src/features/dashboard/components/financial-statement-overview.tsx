"use client";

import { useEffect, useMemo, useState } from "react";
import {
  ArrowUpRight,
  CheckCircle2,
  FileText,
  Info,
} from "lucide-react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { getPeriodInfo } from "./statement-period";
import {
  getStatementStatus,
  isStatementConfirmed,
} from "@/features/statements/status";
import type { FinancialStatement } from "@/features/statements/types";
import { useLoanApplicationStore } from "@/stores/loan-application-store";

interface FinancialStatementOverviewProps {
  statements: FinancialStatement[];
  activeStatementId: number | null;
  isMultiYear: boolean;
  onModeChange: (isMultiYear: boolean) => void;
  onSelectStatement: (id: number) => void;
}

type ComparablePeriodKind = "annual" | "quarter";

function getReportStatus(statement: FinancialStatement) {
  if (statement.isDraft) {
    return { label: "Bản nháp", style: "bg-amber-50 text-amber-800 border-amber-200" };
  }
  if (isStatementConfirmed(statement)) {
    return { label: "Đã xác nhận", style: "bg-emerald-50 text-emerald-800 border-emerald-200" };
  }

  switch (getStatementStatus(statement)) {
    case "REVIEWING_DATA":
      return { label: "Chờ kiểm định", style: "bg-amber-50 text-amber-800 border-amber-200" };
    case "COMPLETED":
      return { label: "Đã trích xuất", style: "bg-slate-100 text-slate-700 border-slate-200" };
    case "QUEUED":
    case "PROCESSING":
    case "OCR_PROCESSING":
      return { label: "Đang xử lý", style: "bg-slate-100 text-slate-700 border-slate-200" };
    case "FAILED":
      return { label: "Xử lý lỗi", style: "bg-rose-50 text-rose-800 border-rose-200" };
    case "CANCELLED":
    case "CANCEL_REQUESTED":
      return { label: "Đã hủy", style: "bg-slate-100 text-slate-700 border-slate-200" };
    default:
      return {
        label: statement.statusDisplayName || statement.processingStatus || "Chưa xác định",
        style: "bg-slate-100 text-slate-700 border-slate-200",
      };
  }
}

function formatReceivedDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Chưa có ngày nhận"
    : date.toLocaleDateString("vi-VN");
}

export function FinancialStatementOverview({
  statements,
  activeStatementId,
  isMultiYear,
  onModeChange,
  onSelectStatement,
}: FinancialStatementOverviewProps) {
  const openCompareDrawer = useLoanApplicationStore(
    (state) => state.openCompareDrawer
  );
  const [periodFilter, setPeriodFilter] = useState<
    "all" | ComparablePeriodKind
  >("all");

  const confirmedStatements = useMemo(
    () => statements.filter(isStatementConfirmed),
    [statements]
  );

  useEffect(() => {
    if (!isMultiYear || confirmedStatements.length === 0) return;
    if (
      confirmedStatements.some(
        (statement) => statement.id === activeStatementId
      )
    ) {
      return;
    }

    const latestConfirmed = [...confirmedStatements].sort((left, right) => {
      const periodOrder = getPeriodInfo(right).sort - getPeriodInfo(left).sort;
      if (periodOrder !== 0) return periodOrder;
      return new Date(right.updatedAt || right.createdAt).getTime() -
        new Date(left.updatedAt || left.createdAt).getTime();
    })[0];

    if (latestConfirmed && latestConfirmed.id !== activeStatementId) {
      onSelectStatement(latestConfirmed.id);
    }
  }, [
    activeStatementId,
    confirmedStatements,
    isMultiYear,
    onSelectStatement,
  ]);

  const selectedStatement =
    statements.find((statement) => statement.id === activeStatementId) ??
    statements[0];
  const selectedPeriod = selectedStatement
    ? getPeriodInfo(selectedStatement)
    : null;

  const visibleStatements = statements.filter((statement) => {
    if (periodFilter === "all") return true;
    return getPeriodInfo(statement).kind === periodFilter;
  });

  const reportCounts = useMemo(() => {
    const counts = new Map<string, number>();
    statements.forEach((statement) => {
      const key = getPeriodInfo(statement).key;
      counts.set(key, (counts.get(key) || 0) + 1);
    });
    return counts;
  }, [statements]);

  const openSource = (statementId: number) => {
    onSelectStatement(statementId);
    openCompareDrawer(statementId);
  };

  return (
    <section aria-label="Danh sách báo cáo tài chính" className="space-y-3 xl:h-full">
      <Card className="overflow-hidden border-slate-200 bg-white shadow-2xs xl:flex xl:h-full xl:max-h-[560px] xl:flex-col">
        <div className="flex flex-col gap-3 border-b border-slate-100 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-bold text-slate-900">
                Danh sách báo cáo tài chính
              </h2>
              <span className="rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[10px] text-slate-600">
                {statements.length} bộ báo cáo
              </span>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-1">
            <Button
              type="button"
              size="sm"
              variant={isMultiYear ? "default" : "ghost"}
              aria-pressed={isMultiYear}
              onClick={() => onModeChange(true)}
              className={`h-8 px-3 text-[11px] ${isMultiYear
                  ? "bg-[#006c49] text-white hover:bg-[#00563a]"
                  : "text-slate-600"
                }`}
            >
              Tổng quan nhiều kỳ
            </Button>
            <Button
              type="button"
              size="sm"
              variant={!isMultiYear ? "default" : "ghost"}
              aria-pressed={!isMultiYear}
              onClick={() => onModeChange(false)}
              className={`h-8 px-3 text-[11px] ${!isMultiYear
                  ? "bg-[#006c49] text-white hover:bg-[#00563a]"
                  : "text-slate-600"
                }`}
            >
              Chi tiết một kỳ
            </Button>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 px-4 py-3">
          <span className="mr-1 text-[10px] font-semibold uppercase tracking-wide text-slate-500">
            Lọc kỳ
          </span>
          {(
            [
              ["all", "Tất cả"],
              ["annual", "Năm"],
              ["quarter", "Quý"],
            ] as const
          ).map(([value, label]) => (
            <button
              key={value}
              type="button"
              aria-pressed={periodFilter === value}
              onClick={() => setPeriodFilter(value)}
              className={`rounded-full border px-2.5 py-1 text-[10px] font-semibold transition-colors ${periodFilter === value
                  ? "border-[#006c49] bg-emerald-50 text-[#006c49]"
                  : "border-slate-200 bg-white text-slate-500 hover:bg-slate-50"
                }`}
            >
              {label}
            </button>
          ))}
        </div>

        {statements.length === 0 ? (
          <div className="flex flex-col items-center gap-2 px-4 py-10 text-center xl:flex-1 xl:justify-center">
            <FileText className="h-7 w-7 text-slate-300" />
            <p className="text-xs font-semibold text-slate-700">
              Chưa có báo cáo tài chính trong hồ sơ này
            </p>
            <p className="max-w-md text-[11px] text-slate-500">
              Tải BCTC lên để bắt đầu trích xuất và phân tích theo từng kỳ.
            </p>
            <Link
              href="/statements/pipeline"
              className="mt-1 inline-flex items-center gap-1 rounded-md bg-[#006c49] px-3 py-2 text-[11px] font-semibold text-white hover:bg-[#00563a]"
            >
              Thêm BCTC <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        ) : visibleStatements.length === 0 ? (
          <p className="px-4 py-8 text-center text-xs text-slate-500 xl:flex-1 xl:content-center">
            Không có báo cáo thuộc loại kỳ đang lọc.
          </p>
        ) : (
          <div className="overflow-x-auto xl:min-h-0 xl:flex-1 xl:overflow-auto">
            <table className="w-full min-w-[900px] text-left">
              <thead className="bg-slate-50">
                <tr className="border-b border-slate-200">
                  <th className="px-4 py-2.5 text-[10px] font-bold uppercase tracking-wide text-slate-500">
                    Kỳ / phiên ghi nhận
                  </th>
                  <th className="px-3 py-2.5 text-[10px] font-bold uppercase tracking-wide text-slate-500">
                    Ngày tiếp nhận
                  </th>
                  <th className="px-3 py-2.5 text-[10px] font-bold uppercase tracking-wide text-slate-500">
                    Tệp báo cáo
                  </th>
                  <th className="px-3 py-2.5 text-[10px] font-bold uppercase tracking-wide text-slate-500">
                    Xử lý / phân tích
                  </th>
                  <th className="px-3 py-2.5 text-right text-[10px] font-bold uppercase tracking-wide text-slate-500">
                    Thao tác
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {visibleStatements.map((statement) => {
                  const period = getPeriodInfo(statement);
                  const status = getReportStatus(statement);
                  const isSelected = statement.id === activeStatementId;
                  const filename =
                    statement.originalFileName ||
                    statement.fileName ||
                    `Tệp BCTC #${statement.id}`;
                  const samePeriodCount = reportCounts.get(period.key) || 1;

                  return (
                    <tr
                      key={statement.id}
                      aria-selected={isSelected}
                      className={`transition-colors ${isSelected ? "bg-emerald-50/70" : "hover:bg-slate-50"
                        }`}
                    >
                      <td className="px-4 py-3">
                        <div className="flex items-start gap-2">
                          {isSelected ? (
                            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#006c49]" />
                          ) : (
                            <span className="mt-0.5 h-4 w-4 shrink-0 rounded-full border border-slate-300" />
                          )}
                          <div>
                            <div className="text-xs font-semibold text-slate-900">
                              {period.label}
                            </div>
                            <div className="mt-0.5 font-mono text-[10px] text-slate-500">
                              Phiên #{statement.id}
                              {samePeriodCount > 1
                                ? ` · ${samePeriodCount} bản ghi cùng kỳ`
                                : ""}
                            </div>
                          </div>
                        </div>
                      </td>
                      <td className="whitespace-nowrap px-3 py-3 text-[11px] text-slate-600">
                        {formatReceivedDate(statement.createdAt)}
                      </td>
                      <td className="max-w-[260px] px-3 py-3">
                        <div className="truncate text-[11px] font-medium text-slate-700" title={filename}>
                          {filename}
                        </div>
                      </td>
                      <td className="px-3 py-3">
                        <span
                          className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-semibold ${status.style}`}
                        >
                          {status.label}
                        </span>
                      </td>
                      <td className="px-3 py-3">
                        <div className="flex justify-end gap-1.5">
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() => {
                              onSelectStatement(statement.id);
                              onModeChange(false);
                            }}
                            className="h-7 border-slate-200 px-2 text-[10px] text-slate-700"
                          >
                            Chọn kỳ
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            onClick={() => openSource(statement.id)}
                            className="h-7 px-2 text-[10px] text-[#006c49]"
                          >
                            Xem tệp gốc
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* {!isMultiYear && selectedStatement && selectedPeriod ? (
        <Card className="border-slate-200 bg-white p-4 shadow-2xs">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-xs font-bold text-slate-900">
                  Chi tiết {selectedPeriod.label}
                </h3>
                <span className="rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[10px] text-slate-600">
                  Phiên #{selectedStatement.id}
                </span>
              </div>
              <p className="mt-1 truncate text-[11px] text-slate-600">
                {selectedStatement.originalFileName ||
                  selectedStatement.fileName ||
                  "Chưa có tên tệp nguồn"}
              </p>
              <p className="mt-1 text-[10px] text-slate-500">
                Mã phiên bản điều chỉnh và loại tài liệu thành phần chưa có
                trong dữ liệu hồ sơ.
              </p>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => openSource(selectedStatement.id)}
              className="h-8 shrink-0 border-slate-200 text-[11px] text-[#006c49]"
            >
              <FileText className="mr-1.5 h-3.5 w-3.5" />
              Xem PDF gốc
            </Button>
          </div>
        </Card>
      ) : null} */}
    </section>
  );
}
