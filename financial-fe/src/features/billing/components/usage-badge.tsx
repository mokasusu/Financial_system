"use client";

import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { useBillingSummary } from "../use-billing-summary";
import { FEATURE_LABELS } from "../types";

/** Compact strip showing the remaining OCR / AI / export credits with a shortcut to /billing. */
export function UsageBadge() {
  const { data } = useBillingSummary();
  if (!data) return null;

  return (
    <div className="flex flex-wrap items-center justify-end gap-2 px-6 pt-2 print:hidden">
      <span className="text-[11px] text-slate-500">
        {data.subscription ? `Gói: ${data.subscription.planName}` : "Gói miễn phí / dùng thử"}
      </span>
      {data.features.map((f) => (
        <Badge
          key={f.feature}
          variant="outline"
          className={f.totalRemaining > 0 ? "text-[11px]" : "text-[11px] border-red-300 text-red-600"}
          title={`Gói: ${f.subscriptionRemaining} · Dùng thử: ${f.trialRemaining} · Lượt lẻ: ${f.purchasedRemaining}`}
        >
          {FEATURE_LABELS[f.feature]}: {f.totalRemaining}
        </Badge>
      ))}
      <Link
        href="/billing"
        className="text-[11px] font-semibold text-[#006c49] hover:underline"
      >
        Nâng cấp / Mua lượt
      </Link>
    </div>
  );
}