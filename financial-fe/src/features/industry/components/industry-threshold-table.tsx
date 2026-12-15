"use client";

import React from "react";
import type { RatioThresholdConfig } from "@/features/dashboard/threshold-store";
import { Input } from "@/components/ui/input";
import { CheckSquare, Square } from "lucide-react";

const CATEGORY_GROUPS = [
  { key: "LIQUIDITY", title: "1. Nhóm Thanh khoản" },
  { key: "SOLVENCY", title: "2. Nhóm Đòn bẩy & Nợ" },
  { key: "PROFITABILITY", title: "3. Nhóm Khả năng sinh lời" },
  { key: "EFFICIENCY", title: "4. Nhóm Hiệu quả hoạt động" },
] as const;

export function validateThresholdConfigs(
  configs: RatioThresholdConfig[]
): string | null {
  for (const item of configs) {
    if (item.direction === "HIGHER_IS_BETTER" && item.safeThreshold < item.warningThreshold) {
      return `Chỉ số "${item.name}": Mốc An toàn (≥ ${item.safeThreshold}) không được nhỏ hơn Mốc Lưu ý (≥ ${item.warningThreshold}).`;
    }
    if (item.direction === "LOWER_IS_BETTER" && item.safeThreshold > item.warningThreshold) {
      return `Chỉ số "${item.name}": Mốc An toàn (≤ ${item.safeThreshold}) không được lớn hơn Mốc Lưu ý (≤ ${item.warningThreshold}).`;
    }
  }
  return null;
}

interface IndustryThresholdTableProps {
  configs: RatioThresholdConfig[];
  onValueChange?: (
    code: string,
    field: "safeThreshold" | "warningThreshold" | "industryBenchmark",
    value: number
  ) => void;
  onToggleKeyRatio?: (code: string) => void;
  compact?: boolean;
  readOnly?: boolean;
}

export function IndustryThresholdTable({
  configs,
  onValueChange,
  onToggleKeyRatio,
  compact = false,
  readOnly = false,
}: IndustryThresholdTableProps) {
  const selectedKeyCount = configs.filter((c) => c.isKeyRatio).length;
  const rowPadding = compact ? "py-2 px-3" : "py-2.5 px-4";
  const inputHeight = compact ? "h-8" : "h-8.5";

  return (
    <div className="rounded-xl border border-slate-200 bg-white shadow-2xs overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead>
            <tr className="bg-slate-50 border-b border-slate-200 text-[11px] font-bold text-slate-600">
              <th className={`${rowPadding} min-w-[210px]`}>Chỉ số tài chính</th>
              <th className={`${rowPadding} w-40 text-emerald-800`}>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-emerald-500" />
                  An toàn
                </span>
              </th>
              <th className={`${rowPadding} w-40 text-amber-800`}>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-amber-500" />
                  Lưu ý
                </span>
              </th>
              <th className={`${rowPadding} w-40 text-slate-700`}>Chuẩn ngành</th>
              <th className={`${rowPadding} w-28 text-center text-slate-700`}>
                Biểu đồ ({selectedKeyCount}/8)
              </th>
            </tr>
          </thead>

          <tbody className="divide-y divide-slate-100">
            {CATEGORY_GROUPS.map((group) => {
              const items = configs.filter((c) => c.category === group.key);
              if (items.length === 0) return null;

              return (
                <React.Fragment key={group.key}>
                  <tr className="bg-slate-50/75 border-y border-slate-200/70">
                    <td
                      colSpan={5}
                      className="py-1.5 px-4 text-[11px] font-bold text-[#006c49] tracking-wide"
                    >
                      {group.title}
                    </td>
                  </tr>

                  {items.map((item) => {
                    const unitSuffix =
                      item.unit === "PERCENT"
                        ? "%"
                        : item.unit === "DAYS"
                        ? "ngày"
                        : "x";
                    const operatorPrefix =
                      item.direction === "HIGHER_IS_BETTER" ? "≥" : "≤";

                    return (
                      <tr
                        key={item.code}
                        className="hover:bg-slate-50/60 transition-colors"
                      >
                        {/* Cột 1: Tên chỉ số */}
                        <td className={rowPadding}>
                          <div className="flex items-center gap-2">
                            <span className="font-semibold text-slate-900">
                              {item.name}
                            </span>
                            {item.isCoreKpi && (
                              <span
                                className="h-1.5 w-1.5 rounded-full bg-[#006c49] shrink-0"
                                title="Chỉ số KPI cốt lõi trên Dashboard"
                              />
                            )}
                          </div>
                        </td>

                        {/* Cột 2: An toàn (Xanh) */}
                        <td className={rowPadding}>
                          {readOnly ? (
                            <div className="inline-flex items-center gap-1 rounded-md border border-emerald-200 bg-emerald-50/40 px-2.5 py-1.5 font-mono text-xs font-semibold text-emerald-900">
                              <span className="text-[11px] text-emerald-700/80">
                                {operatorPrefix}
                              </span>
                              <span>{item.safeThreshold}</span>
                              <span className="text-[11px] font-normal text-slate-500">
                                {unitSuffix}
                              </span>
                            </div>
                          ) : (
                            <div className="relative">
                              <span className="absolute left-2.5 top-1/2 -translate-y-1/2 text-[11px] font-semibold text-emerald-700/80 pointer-events-none">
                                {operatorPrefix}
                              </span>
                              <Input
                                type="number"
                                step="0.01"
                                value={item.safeThreshold}
                                onChange={(e) =>
                                  onValueChange?.(
                                    item.code,
                                    "safeThreshold",
                                    parseFloat(e.target.value) || 0
                                  )
                                }
                                className={`${inputHeight} pl-6 pr-8 text-xs font-mono font-semibold bg-emerald-50/30 border-emerald-200 focus-visible:ring-emerald-500`}
                              />
                              <span className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[11px] text-slate-400 font-medium pointer-events-none">
                                {unitSuffix}
                              </span>
                            </div>
                          )}
                        </td>

                        {/* Cột 3: Lưu ý (Vàng) */}
                        <td className={rowPadding}>
                          {readOnly ? (
                            <div className="inline-flex items-center gap-1 rounded-md border border-amber-200 bg-amber-50/40 px-2.5 py-1.5 font-mono text-xs font-semibold text-amber-900">
                              <span className="text-[11px] text-amber-700/80">
                                {operatorPrefix}
                              </span>
                              <span>{item.warningThreshold}</span>
                              <span className="text-[11px] font-normal text-slate-500">
                                {unitSuffix}
                              </span>
                            </div>
                          ) : (
                            <div className="relative">
                              <span className="absolute left-2.5 top-1/2 -translate-y-1/2 text-[11px] font-semibold text-amber-700/80 pointer-events-none">
                                {operatorPrefix}
                              </span>
                              <Input
                                type="number"
                                step="0.01"
                                value={item.warningThreshold}
                                onChange={(e) =>
                                  onValueChange?.(
                                    item.code,
                                    "warningThreshold",
                                    parseFloat(e.target.value) || 0
                                  )
                                }
                                className={`${inputHeight} pl-6 pr-8 text-xs font-mono font-semibold bg-amber-50/30 border-amber-200 focus-visible:ring-amber-500`}
                              />
                              <span className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[11px] text-slate-400 font-medium pointer-events-none">
                                {unitSuffix}
                              </span>
                            </div>
                          )}
                        </td>

                        {/* Cột 4: Chuẩn ngành */}
                        <td className={rowPadding}>
                          {readOnly ? (
                            <div className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-mono text-xs font-semibold text-slate-800">
                              <span>{item.industryBenchmark}</span>
                              <span className="text-[11px] font-normal text-slate-500">
                                {unitSuffix}
                              </span>
                            </div>
                          ) : (
                            <div className="relative">
                              <Input
                                type="number"
                                step="0.01"
                                value={item.industryBenchmark}
                                onChange={(e) =>
                                  onValueChange?.(
                                    item.code,
                                    "industryBenchmark",
                                    parseFloat(e.target.value) || 0
                                  )
                                }
                                className={`${inputHeight} pr-8 text-xs font-mono font-semibold bg-white border-slate-200`}
                              />
                              <span className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[11px] text-slate-400 font-medium pointer-events-none">
                                {unitSuffix}
                              </span>
                            </div>
                          )}
                        </td>

                        {/* Cột 5: Hiện biểu đồ */}
                        <td className={`${rowPadding} text-center`}>
                          {readOnly ? (
                            <span
                              className="inline-flex items-center justify-center p-1"
                              title={
                                item.isKeyRatio
                                  ? "Đang hiển thị trên biểu đồ so sánh với chuẩn ngành"
                                  : "Không hiển thị trên biểu đồ so sánh"
                              }
                            >
                              {item.isKeyRatio ? (
                                <CheckSquare className="h-4 w-4 text-[#006c49]" />
                              ) : (
                                <Square className="h-4 w-4 text-slate-300" />
                              )}
                            </span>
                          ) : (
                            <button
                              type="button"
                              onClick={() => onToggleKeyRatio?.(item.code)}
                              className="inline-flex items-center justify-center p-1 rounded hover:bg-slate-100 transition-colors"
                              title="Hiển thị chỉ số này trên biểu đồ so sánh với chuẩn ngành"
                            >
                              {item.isKeyRatio ? (
                                <CheckSquare className="h-4 w-4 text-[#006c49]" />
                              ) : (
                                <Square className="h-4 w-4 text-slate-300 hover:text-slate-400" />
                              )}
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </React.Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
