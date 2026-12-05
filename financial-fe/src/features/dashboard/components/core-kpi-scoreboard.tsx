"use client";

import type { CapitalStructure, DashboardKPI } from "../types";
import { Card } from "@/components/ui/card";
import { useRatioThresholds, evaluateRatioHealth } from "../threshold-store";

interface CoreKpiScoreboardProps {
  kpis: DashboardKPI[];
  periodLabel?: string;
  capitalStructure?: CapitalStructure;
}

export function CoreKpiScoreboard({
  kpis,
  periodLabel,
  capitalStructure,
}: CoreKpiScoreboardProps) {
  const { getConfig } = useRatioThresholds();

  const getKpiItem = (code: string) => {
    const found = kpis.find((k) => k.code === code);
    const config = getConfig(code);
    const effectiveConfig = found?.safeThreshold !== undefined && found?.safeThreshold !== null
      ? {
          ...config,
          safeThreshold: Number(found.safeThreshold),
          warningThreshold: Number(found.warningThreshold ?? config.warningThreshold),
          industryBenchmark: Number(found.industryBenchmark ?? config.industryBenchmark),
          direction: found.direction || config.direction,
        }
      : config;
    const evaluation = evaluateRatioHealth(found?.value ?? null, effectiveConfig, found?.bandStatus);

    const isHigher = effectiveConfig.direction === "HIGHER_IS_BETTER";
    const unitSuffix = effectiveConfig.unit === "PERCENT" ? "%" : effectiveConfig.unit === "DAYS" ? " ngày" : "x";

    const safeCriterion = `${isHigher ? "≥" : "≤"} ${effectiveConfig.safeThreshold}${unitSuffix}`;
    const warnCriterion = `${isHigher ? "<" : ">"} ${effectiveConfig.warningThreshold}${unitSuffix}`;
    const conditionText = `Chuẩn ngành: ${safeCriterion} (Lưu ý: ${warnCriterion})`;

    return {
      code,
      name: config.shortName.toUpperCase(),
      value: found?.value ?? null,
      unit: config.unit,
      evaluation,
      config,
      conditionText,
      safeCriterion,
      warnCriterion,
    };
  };

  const items = [
    getKpiItem("CURRENT_RATIO"),
    getKpiItem("DEBT_TO_EQUITY"),
    getKpiItem("ROA"),
    getKpiItem("ROE"),
  ];

  const totalAssets = capitalStructure?.totalAssets ?? 0;
  const equity = capitalStructure?.equity ?? 0;
  const liabilities = capitalStructure?.totalLiabilities ?? 0;
  const equityPercentage =
    totalAssets > 0 && equity >= 0 && liabilities >= 0
      ? Math.round((equity / totalAssets) * 100)
      : null;
  const debtPercentage =
    totalAssets > 0 && equity >= 0 && liabilities >= 0
      ? Math.round((liabilities / totalAssets) * 100)
      : null;

  const getGaugePercentage = (value: number | null, code: string) => {
    if (value === null || value === undefined) return 0;
    const num = Number(value);
    if (code === "CURRENT_RATIO") {
      return Math.min((num / 3.0) * 100, 100);
    }
    if (code === "DEBT_TO_EQUITY") {
      return Math.min((num / 2.0) * 100, 100);
    }
    if (code === "ROA") {
      const val = num * 100 > 1 ? num : num * 100;
      return Math.min((val / 15.0) * 100, 100);
    }
    if (code === "ROE") {
      const val = num * 100 > 1 ? num : num * 100;
      return Math.min((val / 30.0) * 100, 100);
    }
    return 60;
  };

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xs font-bold uppercase tracking-wider text-slate-700">
          Chỉ số tài chính cốt lõi
        </h2>
        {periodLabel && (
          <span className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-500">
            Kỳ dữ liệu: <strong className="text-xs font-bold text-slate-900">{periodLabel}</strong>
          </span>
        )}
      </div>
      <div className="grid grid-cols-1 items-stretch gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {items.map((item) => {
          const percentage = getGaugePercentage(item.value, item.code);
          const { status, formattedValue } = item.evaluation;

          const gaugeBg =
            status === "SAFE"
              ? "bg-[#006c49]"
            : status === "WARNING"
            ? "bg-[#f59e0b]"
            : status === "DANGER"
            ? "bg-[#ef4444]"
            : "bg-slate-300";
          const valueColor =
            status === "SAFE"
              ? "text-[#006c49]"
              : status === "WARNING"
                ? "text-[#b45309]"
                : status === "DANGER"
                  ? "text-[#dc2626]"
                  : "text-slate-400";

          return (
            <Card key={item.code} className="flex h-full flex-col justify-between gap-3 border-slate-200 bg-white p-4 shadow-2xs">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold text-slate-500 uppercase tracking-tight truncate max-w-[170px]" title={item.name}>
                  {item.name}
                </span>
              </div>

              <div>
                <div className={`text-2xl sm:text-3xl font-extrabold tracking-tight font-mono ${valueColor}`}>
                  {formattedValue}
                </div>
                <div className="text-[11px] text-slate-500 mt-1 truncate" title={item.conditionText}>
                  Chuẩn ngành:{" "}
                  <strong className="font-bold text-slate-800">{item.safeCriterion}</strong>{" "}
                  <span className="text-slate-400">
                    (Lưu ý: <strong className="font-semibold text-slate-600">{item.warnCriterion}</strong>)
                  </span>
                </div>
              </div>

              {/* Thanh tiến trình đo lường đổi màu theo 3 mức */}
              <div className="pt-1">
                <div className="h-1.5 w-full bg-slate-100 rounded-full overflow-hidden">
                  <div
                    className={`h-full transition-all duration-500 rounded-full ${gaugeBg}`}
                    style={{ width: `${Math.max(percentage, 5)}%` }}
                  />
                </div>
              </div>
            </Card>
          );
        })}
        <Card className="flex min-h-36 flex-col justify-between border-slate-200 bg-white p-4 shadow-2xs">
          <div className="flex items-center justify-between gap-2">
            <h3 className="truncate text-[11px] font-bold uppercase tracking-tight text-slate-500">
              Cơ cấu nguồn vốn
            </h3>
            <span className="text-[10px] text-slate-400">
              {capitalStructure?.unit || "VND"}
            </span>
          </div>
          {equityPercentage !== null && debtPercentage !== null ? (
            <div className="flex items-center gap-3 pt-2">
              <div
                role="img"
                aria-label={`Cơ cấu nguồn vốn: vốn chủ sở hữu ${equityPercentage}%, nợ phải trả ${debtPercentage}%`}
                className="relative h-20 w-20 shrink-0 rounded-full"
                style={{
                  background: `conic-gradient(#006c49 0 ${equityPercentage}%, #a7f3d0 ${equityPercentage}% 100%)`,
                }}
              >
                <div className="absolute inset-3 flex flex-col items-center justify-center rounded-full bg-white">
                  <span className="font-mono text-base font-bold text-slate-900">
                    {equityPercentage}%
                  </span>
                  <span className="text-[9px] text-slate-500">Vốn CSH</span>
                </div>
              </div>
              <div className="min-w-0 space-y-2 text-[11px]">
                <div>
                  <div className="flex items-center gap-1.5 text-slate-500">
                    <span className="h-2 w-2 shrink-0 rounded-sm bg-[#006c49]" />
                    <span>Vốn CSH:</span>
                  </div>
                  <p className="pl-3.5 font-mono text-sm font-bold text-slate-900">
                    {equityPercentage}%
                  </p>
                </div>
                <div>
                  <div className="flex items-center gap-1.5 text-slate-500">
                    <span className="h-2 w-2 shrink-0 rounded-sm bg-emerald-200" />
                    <span>Nợ phải trả:</span>
                  </div>
                  <p className="pl-3.5 font-mono text-sm font-bold text-slate-900">
                    {debtPercentage}%
                  </p>
                </div>
              </div>
            </div>
          ) : (
            <p className="py-5 text-center text-[11px] text-slate-500">
              Chưa có dữ liệu cơ cấu nguồn vốn
            </p>
          )}
        </Card>
      </div>
    </div>
  );
}

