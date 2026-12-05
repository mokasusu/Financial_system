"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertCircle, LoaderCircle } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { dashboardService } from "@/features/dashboard/services";
import type { DashboardFinancialGrowthPoint } from "@/features/dashboard/types";

type ComparablePeriodKind = DashboardFinancialGrowthPoint["periodKind"];

const SERIES = [
  {
    key: "netRevenue",
    label: "Doanh thu thuần",
    color: "#2563eb",
  },
  {
    key: "netProfit",
    label: "Lợi nhuận sau thuế",
    color: "#006c49",
  },
  {
    key: "totalAssets",
    label: "Tổng tài sản",
    color: "#64748b",
  },
  {
    key: "totalLiabilities",
    label: "Nợ phải trả",
    color: "#d97706",
  },
] as const;

function formatCompactAmount(value: number) {
  return new Intl.NumberFormat("vi-VN", {
    notation: "compact",
    maximumFractionDigits: 1,
  }).format(value);
}

function formatFullAmount(value: number) {
  return `${new Intl.NumberFormat("vi-VN", {
    maximumFractionDigits: 2,
  }).format(value)} ₫`;
}

interface FinancialGrowthChartProps {
  loanApplicationId?: number;
}

export function FinancialGrowthChart({
  loanApplicationId,
}: FinancialGrowthChartProps) {
  const [periodKind, setPeriodKind] =
    useState<ComparablePeriodKind>("annual");
  const hasLoanApplication =
    typeof loanApplicationId === "number" && loanApplicationId > 0;

  const {
    data: periods = [],
    isLoading,
    isError,
    error,
  } = useQuery({
    queryKey: ["dashboard-financial-growth", loanApplicationId],
    queryFn: () => {
      if (!hasLoanApplication || loanApplicationId === undefined) {
        throw new Error("Vui lòng chọn hồ sơ vay vốn");
      }
      return dashboardService.getFinancialGrowth(loanApplicationId);
    },
    enabled: hasLoanApplication,
    staleTime: 30 * 1000,
  });

  const hasAnnualPeriods = periods.some(
    (period) => period.periodKind === "annual"
  );
  const hasQuarterPeriods = periods.some(
    (period) => period.periodKind === "quarter"
  );
  const selectedPeriodKind =
    periodKind === "annual" && !hasAnnualPeriods && hasQuarterPeriods
      ? "quarter"
      : periodKind === "quarter" && !hasQuarterPeriods && hasAnnualPeriods
        ? "annual"
        : periodKind;

  const periodPoints = useMemo(
    () => periods.filter((period) => period.periodKind === selectedPeriodKind),
    [periods, selectedPeriodKind]
  );
  const chartData = useMemo(
    () =>
      periodPoints.map((point) => ({
        period: point.periodLabel,
        netRevenue: point.netRevenue,
        netProfit: point.netProfit,
        totalAssets: point.totalAssets,
        totalLiabilities: point.totalLiabilities,
      })),
    [periodPoints]
  );
  const hasFinancialValues = chartData.some((point) =>
    SERIES.some((series) => point[series.key] !== null)
  );
  const failureMessage =
    error instanceof Error ? error.message : "Lỗi không xác định";

  return (
    <Card className="h-full border-slate-200 bg-white">
      <CardHeader className="gap-3 pb-2 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <CardTitle className="text-xs font-bold uppercase tracking-wider text-slate-700">
            Tăng trưởng tài chính
          </CardTitle>
          <p className="mt-1 max-w-md text-[10px] leading-relaxed text-slate-500">
            Giá trị hiện tại (VND) từ từng báo cáo tài chính đã xác nhận.
          </p>
        </div>
        <div
          className="flex shrink-0 items-center gap-1 rounded-md border border-slate-200 bg-slate-50 p-1"
          role="group"
          aria-label="Chọn loại kỳ cho biểu đồ tăng trưởng"
        >
          <button
            type="button"
            aria-pressed={selectedPeriodKind === "annual"}
            disabled={!hasAnnualPeriods}
            onClick={() => setPeriodKind("annual")}
            className={`rounded px-2.5 py-1 text-[10px] font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${
              selectedPeriodKind === "annual"
                ? "bg-[#006c49] text-white"
                : "text-slate-600 hover:bg-white"
            }`}
          >
            Theo năm
          </button>
          <button
            type="button"
            aria-pressed={selectedPeriodKind === "quarter"}
            disabled={!hasQuarterPeriods}
            onClick={() => setPeriodKind("quarter")}
            className={`rounded px-2.5 py-1 text-[10px] font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${
              selectedPeriodKind === "quarter"
                ? "bg-[#006c49] text-white"
                : "text-slate-600 hover:bg-white"
            }`}
          >
            Theo quý
          </button>
        </div>
      </CardHeader>
      <CardContent className="h-[320px] pt-2">
        {!hasLoanApplication ? (
          <div className="flex h-full items-center justify-center text-xs text-slate-500">
            Chọn hồ sơ vay vốn để xem số liệu tài chính.
          </div>
        ) : isLoading ? (
          <div className="flex h-full items-center justify-center gap-2 text-xs text-slate-500">
            <LoaderCircle className="h-4 w-4 animate-spin text-[#006c49]" />
            Đang tải số liệu tài chính...
          </div>
        ) : isError ? (
          <div
            role="alert"
            className="flex h-full items-center justify-center gap-2 text-xs text-rose-700"
          >
            <AlertCircle className="h-4 w-4 shrink-0" />
            Không tải được số liệu BCTC: {failureMessage}
          </div>
        ) : periodPoints.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center gap-1 text-center">
            <p className="text-xs font-semibold text-slate-700">
              Chưa có BCTC đã xác nhận{" "}
              {selectedPeriodKind === "annual" ? "theo năm" : "theo quý"}
            </p>
            <p className="text-[10px] text-slate-500">
              Chọn loại kỳ khác hoặc xác nhận thêm báo cáo tài chính.
            </p>
          </div>
        ) : !hasFinancialValues ? (
          <div className="flex h-full flex-col items-center justify-center gap-1 text-center">
            <p className="text-xs font-semibold text-slate-700">
              Chưa có số liệu cho các chỉ tiêu trên biểu đồ
            </p>
            <p className="max-w-sm text-[10px] leading-relaxed text-slate-500">
              Các báo cáo đã xác nhận chưa có giá trị hiện tại cho bốn chỉ tiêu
              tài chính.
            </p>
          </div>
        ) : (
          <div
            className="h-full w-full"
            role="img"
            aria-label={`Biểu đồ giá trị doanh thu thuần, lợi nhuận sau thuế, tổng tài sản và nợ phải trả theo ${selectedPeriodKind === "annual" ? "năm" : "quý"}`}
          >
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={chartData}
                margin={{ top: 10, right: 12, bottom: 4, left: 0 }}
              >
                <CartesianGrid
                  stroke="#e2e8f0"
                  strokeDasharray="3 3"
                  vertical={false}
                />
                <XAxis
                  dataKey="period"
                  tick={{ fontSize: 10, fill: "#64748b" }}
                  axisLine={{ stroke: "#cbd5e1" }}
                  tickLine={false}
                />
                <YAxis
                  width={48}
                  tick={{ fontSize: 10, fill: "#64748b" }}
                  axisLine={false}
                  tickLine={false}
                  tickFormatter={(value: number) => formatCompactAmount(value)}
                />
                <ReferenceLine y={0} stroke="#94a3b8" />
                <Tooltip
                  formatter={(value, name) => [
                    typeof value === "number" ? formatFullAmount(value) : "—",
                    String(name),
                  ]}
                  labelStyle={{ color: "#334155", fontSize: 11 }}
                  contentStyle={{
                    border: "1px solid #e2e8f0",
                    borderRadius: 8,
                    fontSize: 11,
                  }}
                />
                <Legend
                  verticalAlign="bottom"
                  wrapperStyle={{ fontSize: "10px", paddingTop: "8px" }}
                />
                {SERIES.map((series) => (
                  <Line
                    key={series.key}
                    type="monotone"
                    dataKey={series.key}
                    name={series.label}
                    stroke={series.color}
                    strokeWidth={2}
                    dot={{ r: 2.5, fill: series.color }}
                    activeDot={{ r: 4 }}
                    connectNulls={false}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
