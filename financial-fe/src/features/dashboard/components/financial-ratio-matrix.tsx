"use client";

import { useState } from "react";
import type { DashboardCategory } from "../types";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { SlidersHorizontal } from "lucide-react";
import { useIsAdmin } from "@/features/auth/roles";
import {
  evaluateRatioHealth,
  useRatioThresholds,
  type RatioHealthStatus,
} from "../threshold-store";
import { QuickEditThresholdsModal } from "./quick-edit-thresholds-modal";

interface FinancialRatioMatrixProps {
  financialRatios?: DashboardCategory[];
}

const CATEGORY_GROUPS = [
  { key: "LIQUIDITY", name: "Thanh khoản" },
  { key: "SOLVENCY", name: "Đòn bẩy" },
  { key: "PROFITABILITY", name: "Sinh lời" },
  { key: "EFFICIENCY", name: "Hoạt động" },
] as const;

const STATUS_STYLES: Record<
  RatioHealthStatus,
  { row: string; value: string }
> = {
  SAFE: {
    row: "border-emerald-100 bg-emerald-50/60",
    value: "bg-emerald-100 text-emerald-800",
  },
  WARNING: {
    row: "border-amber-100 bg-amber-50/70",
    value: "bg-amber-100 text-amber-800",
  },
  DANGER: {
    row: "border-rose-100 bg-rose-50/70",
    value: "bg-rose-100 text-rose-800",
  },
  INSUFFICIENT_DATA: {
    row: "border-slate-200 bg-slate-50",
    value: "bg-slate-200 text-slate-700",
  },
};

export function FinancialRatioMatrix({
  financialRatios,
}: FinancialRatioMatrixProps) {
  const isAdmin = useIsAdmin();
  const [isModalOpen, setIsModalOpen] = useState(false);
  const { thresholds } = useRatioThresholds();

  const apiRatioMap = new Map<string, { value: number | null; bandStatus?: string }>();
  financialRatios?.forEach((category) => {
    category.ratios?.forEach((ratio) => {
      if (ratio.code) {
        apiRatioMap.set(ratio.code.toUpperCase(), {
          value: ratio.value ?? null,
          bandStatus: ratio.bandStatus,
        });
      }
    });
  });

  const matrixData = CATEGORY_GROUPS.map((category) => ({
    ...category,
    items: thresholds
      .filter((threshold) => threshold.category === category.key)
      .map((config) => {
        const apiEntry = apiRatioMap.get(config.code.toUpperCase());
        const evaluation = evaluateRatioHealth(
          apiEntry?.value ?? null,
          config,
          apiEntry?.bandStatus
        );
        const unitSuffix =
          config.unit === "PERCENT" ? "%" : config.unit === "DAYS" ? " ngày" : "x";
        const isHigher = config.direction === "HIGHER_IS_BETTER";
        const tooltip =
          `${config.name}\n` +
          `Giá trị thực tế: ${evaluation.formattedValue}\n` +
          `Mốc an toàn: ${isHigher ? "≥" : "≤"} ${config.safeThreshold}${unitSuffix}\n` +
          `Mốc lưu ý: ${isHigher ? "≥" : "≤"} ${config.warningThreshold}${unitSuffix}\n` +
          `Công thức: ${config.formula}`;

        return {
          code: config.code,
          name: config.shortName,
          fullName: config.name,
          value: evaluation.formattedValue,
          status: evaluation.status,
          tooltip,
        };
      }),
  }));
  const hasRatios = matrixData.some((category) => category.items.length > 0);

  return (
    <>
      <Card className="w-full bg-white">
        <CardHeader className="flex flex-row items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div>
            <CardTitle className="text-xs font-bold uppercase tracking-wider text-slate-700">
              Ma trận cảnh báo rủi ro tài chính · {thresholds.length} chỉ số
            </CardTitle>
            <p className="mt-1 text-[10px] text-slate-500">
              Theo dõi các tỷ số theo bốn nhóm tài chính.
            </p>
          </div>
          {isAdmin && (
            <button
              type="button"
              onClick={() => setIsModalOpen(true)}
              className="flex shrink-0 items-center gap-1 text-[11px] font-semibold text-[#006c49] transition-colors hover:text-[#005237] hover:underline"
            >
              <SlidersHorizontal className="h-3 w-3" />
              <span>Tùy chỉnh ngưỡng</span>
            </button>
          )}
        </CardHeader>

        <CardContent className="p-4">
          {hasRatios ? (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {matrixData.map((category) => (
                <section
                  key={category.key}
                  aria-labelledby={`ratio-group-${category.key}`}
                  className="min-w-0"
                >
                  <div className="mb-2 flex items-center justify-between border-b border-slate-100 pb-2">
                    <h3
                      id={`ratio-group-${category.key}`}
                      className="text-[11px] font-bold uppercase tracking-wide text-slate-600"
                    >
                      {category.name}
                    </h3>
                    <span className="font-mono text-[10px] text-slate-400">
                      {category.items.length}
                    </span>
                  </div>

                  <div className="space-y-2">
                    {category.items.map((item) => {
                      const styles = STATUS_STYLES[item.status];
                      return (
                        <div
                          key={item.code}
                          title={item.tooltip}
                          className={`flex min-h-[64px] items-center justify-between gap-3 rounded-lg border px-3 py-2.5 ${styles.row}`}
                        >
                          <span
                            className="min-w-0 flex-1 text-xs font-bold leading-snug text-slate-800"
                            title={item.fullName}
                          >
                            {item.name}
                          </span>
                          <span
                            className={`shrink-0 rounded-md px-2.5 py-1 font-mono text-sm font-extrabold tracking-tight sm:text-base ${styles.value}`}
                          >
                            {item.value}
                          </span>
                        </div>
                      );
                    })}
                  </div>
                </section>
              ))}
            </div>
          ) : (
            <p className="py-8 text-center text-xs text-slate-500">
              Chưa có chỉ số tài chính được cấu hình.
            </p>
          )}

          <div className="mt-4 flex flex-wrap items-center justify-end gap-x-4 gap-y-2 border-t border-slate-100 pt-3 text-[10px] text-slate-500">
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-emerald-500" />
              An toàn / Đạt chuẩn
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-amber-500" />
              Cần lưu ý
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-rose-500" />
              Rủi ro cao
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-slate-300" />
              Chưa đủ dữ liệu
            </span>
          </div>
        </CardContent>
      </Card>

      {isAdmin && (
        <QuickEditThresholdsModal
          isOpen={isModalOpen}
          onClose={() => setIsModalOpen(false)}
          initialTab="matrix14"
        />
      )}
    </>
  );
}
