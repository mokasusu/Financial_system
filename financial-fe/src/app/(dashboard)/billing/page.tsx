"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { billingService } from "@/features/billing/services";
import { useBillingSummary } from "@/features/billing/use-billing-summary";
import {
  FEATURE_LABELS,
  type OrderItemType,
  type PaymentOrderStatus,
} from "@/features/billing/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const money = (v: number) => new Intl.NumberFormat("vi-VN").format(v) + " đ";
const fmt = (s?: string | null) => (s ? new Date(s).toLocaleString("vi-VN") : "—");
const errMsg = (e: unknown) => (e as { message?: string })?.message || "Có lỗi xảy ra";

const ORDER_STATUS_LABEL: Record<PaymentOrderStatus, string> = {
  PENDING: "Chờ thanh toán",
  PAID: "Đã thanh toán",
  FAILED: "Thất bại",
  EXPIRED: "Hết hạn",
};

export default function BillingPage() {
  const router = useRouter();
  const { data: summary, isLoading: loadingSummary } = useBillingSummary();
  const { data: catalog, isLoading: loadingCatalog } = useQuery({
    queryKey: ["billing", "catalog"],
    queryFn: billingService.getCatalog,
  });
  const [historyTab, setHistoryTab] = useState<"orders" | "usage">("orders");
  const [error, setError] = useState<string | null>(null);

  const { data: ordersPage } = useQuery({
    queryKey: ["billing", "orders"],
    queryFn: () => billingService.listOrders(0, 20),
    enabled: historyTab === "orders",
  });
  const { data: usagePage } = useQuery({
    queryKey: ["billing", "usage"],
    queryFn: () => billingService.listUsage(0, 20),
    enabled: historyTab === "usage",
  });

  const buy = useMutation({
    mutationFn: ({ type, id }: { type: OrderItemType; id: number }) =>
      billingService.createOrder(type, id),
    onSuccess: (order) => {
      setError(null);
      router.push(`/billing/checkout/${order.id}`);
    },
    onError: (e) => setError(errMsg(e)),
  });

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-lg font-bold text-slate-900">Gói cước & Lượt sử dụng</h1>
        <p className="text-xs text-slate-500">
          Nhập thủ công chỉ số và nhận xét luôn miễn phí. Nâng cấp gói hoặc mua lượt lẻ để dùng OCR, AI phân tích và xuất tờ trình.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-xs text-red-700">
          {error}
        </div>
      )}

      {/* Current balance */}
      <Card className="bg-white shadow-xs">
        <CardHeader className="border-b border-slate-100 pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-sm font-semibold">Số dư lượt hiện tại</CardTitle>
              <CardDescription className="text-xs">
                {loadingSummary
                  ? "Đang tải..."
                  : summary?.subscription
                    ? `Đang dùng ${summary.subscription.planName} · Hết hạn: ${fmt(summary.subscription.endAt)}`
                    : "Chưa đăng ký gói cước (đang dùng lượt dùng thử / lượt lẻ)"}
              </CardDescription>
            </div>
            <Badge variant={summary?.subscription ? "default" : "outline"}>
              {summary?.subscription ? summary.subscription.planName : "Miễn phí"}
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 p-4 md:grid-cols-3">
          {summary?.features.map((f) => (
            <div key={f.feature} className="rounded-xl border border-slate-200 p-4 space-y-1">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-700">
                  {FEATURE_LABELS[f.feature]}
                </span>
                <span className="text-xl font-bold text-[#006c49]">{f.totalRemaining}</span>
              </div>
              <div className="text-[11px] text-slate-500">
                Gói: {f.subscriptionRemaining}/{f.subscriptionLimit} · Dùng thử: {f.trialRemaining} · Lượt lẻ: {f.purchasedRemaining}
              </div>
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Plans */}
      <div className="space-y-3">
        <h2 className="text-sm font-bold text-slate-800">Gói cước định kỳ (không cộng dồn sang kỳ sau)</h2>
        {loadingCatalog ? (
          <div className="text-xs text-slate-400">Đang tải bảng giá...</div>
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {catalog?.plans.map((p) => (
              <Card key={p.id} className="flex flex-col justify-between bg-white shadow-xs">
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between gap-2">
                    <CardTitle className="text-base font-bold text-slate-900">{p.name}</CardTitle>
                    <Badge variant="outline">
                      {p.billingCycle === "MONTHLY" ? "Tháng" : "Năm"}
                    </Badge>
                  </div>
                  <div className="pt-1 text-2xl font-bold text-[#006c49]">{money(p.price)}</div>
                  {p.description && (
                    <CardDescription className="text-xs">{p.description}</CardDescription>
                  )}
                </CardHeader>
                <CardContent className="space-y-4">
                  <ul className="space-y-1 text-xs text-slate-600">
                    <li>• {p.ocrQuota} lượt OCR báo cáo tài chính</li>
                    <li>• {p.aiQuota} lượt AI phân tích chuyên sâu</li>
                    <li>• {p.exportQuota} lượt xuất tờ trình tín dụng</li>
                  </ul>
                  <Button
                    className="w-full bg-[#006c49] text-white hover:bg-[#00563a]"
                    disabled={buy.isPending}
                    onClick={() => buy.mutate({ type: "PLAN", id: p.id })}
                  >
                    {buy.isPending ? "Đang tạo đơn..." : "Đăng ký gói"}
                  </Button>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>

      {/* Loose credit packs */}
      <div className="space-y-3">
        <h2 className="text-sm font-bold text-slate-800">Mua thêm lượt lẻ (không giới hạn thời gian)</h2>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {catalog?.creditPacks.map((pack) => (
            <Card key={pack.id} className="flex flex-col justify-between bg-white shadow-xs">
              <CardHeader className="pb-2">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-sm font-bold text-slate-900">{pack.name}</CardTitle>
                  <Badge variant="outline">{FEATURE_LABELS[pack.feature]}</Badge>
                </div>
                <div className="pt-1 text-xl font-bold text-slate-900">{money(pack.price)}</div>
                <CardDescription className="text-xs">
                  +{pack.quantity} lượt {FEATURE_LABELS[pack.feature]}, không hết hạn
                </CardDescription>
              </CardHeader>
              <CardContent>
                <Button
                  variant="outline"
                  className="w-full border-[#006c49] text-[#006c49] hover:bg-emerald-50"
                  disabled={buy.isPending}
                  onClick={() => buy.mutate({ type: "CREDIT", id: pack.id })}
                >
                  Mua ngay
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>

      {/* History */}
      <Card className="bg-white shadow-xs">
        <CardHeader className="flex-row items-center justify-between border-b border-slate-100 pb-3">
          <CardTitle className="text-sm font-semibold">Lịch sử</CardTitle>
          <div className="flex gap-2">
            <Button
              size="sm"
              variant={historyTab === "orders" ? "default" : "outline"}
              onClick={() => setHistoryTab("orders")}
            >
              Giao dịch
            </Button>
            <Button
              size="sm"
              variant={historyTab === "usage" ? "default" : "outline"}
              onClick={() => setHistoryTab("usage")}
            >
              Lượt sử dụng
            </Button>
          </div>
        </CardHeader>
        <CardContent className="p-0 overflow-x-auto">
          {historyTab === "orders" ? (
            <table className="w-full text-left text-xs">
              <thead className="text-slate-500 border-b">
                <tr>
                  <th className="p-3">Mã giao dịch</th>
                  <th>Sản phẩm</th>
                  <th>Số tiền</th>
                  <th>Trạng thái</th>
                  <th>Thời gian</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {(ordersPage?.items ?? []).length === 0 ? (
                  <tr>
                    <td colSpan={6} className="p-4 text-slate-400">Chưa có giao dịch nào.</td>
                  </tr>
                ) : (
                  ordersPage!.items.map((o) => (
                    <tr key={o.id} className="border-b last:border-0">
                      <td className="p-3 font-mono">{o.txnRef}</td>
                      <td className="font-medium text-slate-800">{o.itemName}</td>
                      <td>{money(o.amount)}</td>
                      <td>
                        <Badge
                          variant={o.status === "PAID" ? "default" : "outline"}
                          className={
                            o.status === "FAILED" || o.status === "EXPIRED"
                              ? "border-red-300 text-red-600"
                              : ""
                          }
                        >
                          {ORDER_STATUS_LABEL[o.status]}
                        </Badge>
                      </td>
                      <td>{fmt(o.paidAt || o.createdAt)}</td>
                      <td className="pr-3 text-right">
                        {o.status === "PENDING" && (
                          <Link href={`/billing/checkout/${o.id}`}>
                            <Button size="xs" variant="outline">Tiếp tục thanh toán</Button>
                          </Link>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="text-slate-500 border-b">
                <tr>
                  <th className="p-3">Thời gian</th>
                  <th>Tính năng</th>
                  <th>Đối tượng</th>
                  <th>Nguồn trừ</th>
                  <th>Trạng thái</th>
                </tr>
              </thead>
              <tbody>
                {(usagePage?.items ?? []).length === 0 ? (
                  <tr>
                    <td colSpan={5} className="p-4 text-slate-400">Chưa có lượt sử dụng nào.</td>
                  </tr>
                ) : (
                  usagePage!.items.map((u) => (
                    <tr key={u.id} className="border-b last:border-0">
                      <td className="p-3">{fmt(u.createdAt)}</td>
                      <td>{FEATURE_LABELS[u.feature]}</td>
                      <td>#{u.refId}</td>
                      <td>{u.source}</td>
                      <td>{u.status}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}