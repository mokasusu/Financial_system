"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { useQuotaStore } from "@/stores/quota-store";
import { BILLING_SUMMARY_KEY } from "../use-billing-summary";
import { FEATURE_LABELS } from "../types";

/** Global dialog shown when an API call fails with 402 QUOTA_EXCEEDED. */
export function QuotaExceededModal() {
  const router = useRouter();
  const { isOpen, feature, message, close } = useQuotaStore();
  const queryClient = useQueryClient();

  useEffect(() => {
    if (isOpen) {
      void queryClient.invalidateQueries({ queryKey: BILLING_SUMMARY_KEY });
    }
  }, [isOpen, queryClient]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/40 p-4">
      <div role="dialog" aria-modal="true" className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl space-y-3">
        <h2 className="text-base font-bold text-slate-900">
          Đã hết lượt {feature ? FEATURE_LABELS[feature] : "sử dụng"}
        </h2>
        <p className="text-sm text-slate-600">
          {message || "Bạn đã dùng hết lượt cho tính năng này. Vui lòng nâng cấp gói hoặc mua thêm lượt lẻ."}
        </p>
        <p className="text-xs text-slate-400">
          Bạn vẫn có thể nhập thủ công chỉ số và nhận xét hoàn toàn miễn phí.
        </p>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="outline" onClick={close}>
            Đóng
          </Button>
          <Button
            type="button"
            className="bg-[#006c49] text-white hover:bg-[#00563a]"
            onClick={() => {
              close();
              router.push("/billing");
            }}
          >
            Nâng cấp / Mua lượt
          </Button>
        </div>
      </div>
    </div>
  );
}