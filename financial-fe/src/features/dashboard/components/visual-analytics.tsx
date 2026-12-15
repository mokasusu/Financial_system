"use client";

import { useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";
import type { DashboardVisualAnalytics } from "../types";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { useRatioThresholds } from "../threshold-store";
import { QuickEditThresholdsModal } from "./quick-edit-thresholds-modal";
import { useIsAdmin } from "@/features/auth/roles";
import { SlidersHorizontal } from "lucide-react";

interface VisualAnalyticsProps {
  data: DashboardVisualAnalytics;
  companyShortName?: string;
}

export function VisualAnalytics({
  data,
  companyShortName = "Doanh nghiệp",
}: VisualAnalyticsProps) {
  const isAdmin = useIsAdmin();
  const [isModalOpen, setIsModalOpen] = useState(false);
  const { thresholds } = useRatioThresholds();

  // 1. Data for 8 Key Ratios Bar Chart from configured key ratios
  const keyConfigs = thresholds.filter((t) => t.isKeyRatio).slice(0, 8);

  const chartData = keyConfigs.flatMap((config) => {
    const found = data.ratioComparisons?.find(
      (rc) => rc.ratioCode?.toUpperCase() === config.code.toUpperCase()
    );
    if (
      typeof found?.actualValue !== "number" ||
      !Number.isFinite(found.actualValue)
    ) {
      return [];
    }

    const isPercent =
      config.unit === "PERCENT" || found?.unit === "PERCENT" || found?.unit === "%";

    const rawVal = found.actualValue;
    let pctActual = 0;
    if (rawVal !== null && rawVal !== undefined) {
      pctActual = isPercent
        ? Math.abs(rawVal) <= 1.0 && rawVal !== 0
          ? rawVal * 100
          : rawVal
        : 0;
    }

    const pctBenchmark = config.industryBenchmark;

    // Quy đổi về hệ số lần (times: chia 100 nếu là %) để đồng nhất thang đo trục tung
    const chartActual = isPercent ? pctActual / 100 : rawVal;
    const chartBenchmark = isPercent ? pctBenchmark / 100 : pctBenchmark;

    return {
      name: config.shortName,
      fullName: config.name,
      actual: Number(chartActual.toFixed(2)),
      benchmark: Number(chartBenchmark.toFixed(2)),
      isPercent,
      origActual: Number(pctActual.toFixed(2)),
      origBenchmark: Number(pctBenchmark.toFixed(2)),
      unit: isPercent ? "%" : config.unit === "DAYS" ? " ngày" : "x",
    };
  });

  return (
    <div>
      <Card className="h-full bg-white">
        <CardHeader className="pb-2 flex flex-row items-center justify-between">
          <div>
            <CardTitle className="text-xs font-bold uppercase tracking-wider text-slate-700">
              SO SÁNH 8 TỶ SỐ TÀI CHÍNH TRỌNG YẾU VS NGƯỠNG NGÀNH
            </CardTitle>
            <p className="text-[10px] text-slate-400 mt-0.5">
              Đồng nhất thang đo: các chỉ số (%) được quy đổi sang hệ số lần (x) trên biểu đồ
            </p>
          </div>
          {isAdmin && (
            <button
              onClick={() => setIsModalOpen(true)}
              className="text-[11px] font-semibold text-[#006c49] hover:text-[#005237] hover:underline flex items-center gap-1 cursor-pointer transition-colors shrink-0"
            >
              <SlidersHorizontal className="h-3 w-3" />
              <span>Tùy chỉnh ngưỡng</span>
            </button>
          )}
        </CardHeader>
        <CardContent className="h-72 pt-2 flex items-center justify-center">
          {chartData.length > 0 ? (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={chartData}
                margin={{ top: 10, right: 10, left: -10, bottom: 25 }}
              >
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                <XAxis
                  dataKey="name"
                  tick={{ fontSize: 10, fill: "#64748b" }}
                  angle={-15}
                  textAnchor="end"
                  interval={0}
                />
                <YAxis
                  tick={{ fontSize: 10, fill: "#64748b" }}
                  tickFormatter={(val) => `${val}x`}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#ffffff",
                    borderColor: "#e2e8f0",
                    borderRadius: "8px",
                    fontSize: "12px",
                  }}
                  formatter={(val, name, item) => {
                    const isPct = item.payload?.isPercent;
                    const num = Number(val);
                    if (isPct) {
                      return [`${num.toFixed(2)}x (${(num * 100).toFixed(2)}%)`, String(name)];
                    }
                    return [`${num.toFixed(2)}x`, String(name)];
                  }}
                />
                <Legend
                  verticalAlign="top"
                  align="left"
                  wrapperStyle={{ fontSize: "11px", paddingBottom: "10px" }}
                />
                <Bar
                  name={`Thực tế ${companyShortName}`}
                  dataKey="actual"
                  fill="#006c49"
                  radius={[4, 4, 0, 0]}
                />
                <Bar
                  name="Ngưỡng An toàn Ngành"
                  dataKey="benchmark"
                  fill="#6ee7b7"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="text-center text-slate-400 space-y-1">
              <p className="font-semibold text-xs text-slate-600">
                Chưa có dữ liệu so sánh tỷ số
              </p>
              <p className="text-[11px] text-slate-400">
                Dữ liệu sẽ được hiển thị khi BCTC hoàn tất bước tính toán.
              </p>
            </div>
          )}
        </CardContent>
      </Card>

      {isAdmin && (
        <QuickEditThresholdsModal
          isOpen={isModalOpen}
          onClose={() => setIsModalOpen(false)}
          initialTab="key8"
        />
      )}
    </div>
  );
}

