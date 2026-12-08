"use client";

import { use, useEffect, useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { billingService } from "@/features/billing/services";
import { BILLING_SUMMARY_KEY } from "@/features/billing/use-billing-summary";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { CheckCircle2, Clock, QrCode, XCircle, ArrowLeft } from "lucide-react";

const money = (v: number) => new Intl.NumberFormat("vi-VN").format(v) + " đ";
const errMsg = (e: unknown) => (e as { message?: string })?.message || "Có lỗi xảy ra";

function formatCountdown(ms: number): string {
  if (ms <= 0) return "00:00";
  const totalSec = Math.floor(ms / 1000);
  const m = String(Math.floor(totalSec / 60)).padStart(2, "0");
  const s = String(totalSec % 60).padStart(2, "0");
  return `${m}:${s}`;
}

export default function BillingCheckoutPage({
  params,
}: {
  params: Promise<{ orderId: string }>;
}) {
  const resolved = use(params);
  const orderId = Number(resolved.orderId);
  const qc = useQueryClient();
  const [now, setNow] = useState(() => Date.now());
  const [error, setError] = useState<string | null>(null);

  const { data: order, isLoading } = useQuery({
    queryKey: ["billing", "order", orderId],
    queryFn: () => billingService.getOrder(orderId),
    enabled: Number.isFinite(orderId) && orderId > 0,
    refetchInterval: (query) => (query.state.data?.status === "PENDING" ? 5000 : false),
  });

  useEffect(() => {
    if (order?.status !== "PENDING") return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [order?.status]);

  const pay = useMutation({
    mutationFn: (success: boolean) => billingService.mockPay(orderId, success),
    onSuccess: (updated) => {
      setError(null);
      qc.setQueryData(["billing", "order", orderId], updated);
      void qc.invalidateQueries({ queryKey: BILLING_SUMMARY_KEY });
      void qc.invalidateQueries({ queryKey: ["billing", "orders"] });
    },
    onError: (e) => setError(errMsg(e)),
  });

  if (isLoading) {
    return <div className="mx-auto max-w-2xl p-6 text-xs text-slate-500">Đang tải đơn thanh toán...</div>;
  }

  if (!order) {
    return (
      <div className="mx-auto max-w-2xl space-y-3 p-6">
        <p className="text-sm text-red-600">Không tìm thấy đơn thanh toán.</p>
        <Link href="/billing">
          <Button variant="outline" size="sm">Quay lại trang Gói cước</Button>
        </Link>
      </div>
    );
  }

  const remainingMs = new Date(order.expiresAt).getTime() - now;
  const isPending = order.status === "PENDING" && remainingMs > 0;

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <Link href="/billing" className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-slate-800">
        <ArrowLeft className="h-3.5 w-3.5" />
        Quay lại Gói cước & Lượt sử dụng
      </Link>

      <Card className="bg-white shadow-xs">
        <CardHeader className="border-b border-slate-100">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="flex items-center gap-2 text-base font-bold text-slate-900">
                <QrCode className="h-5 w-5 text-[#006c49]" />
                Thanh toán VNPay QR
              </CardTitle>
              <CardDescription className="text-xs">
                Mã đơn: <span className="font-mono font-semibold text-slate-700">{order.txnRef}</span>
                {order.mock && " · Chế độ thanh toán giả lập (không trừ tiền thật)"}
              </CardDescription>
            </div>
            <Badge
              variant={order.status === "PAID" ? "default" : "outline"}
              className={
                order.status === "FAILED" || order.status === "EXPIRED"
                  ? "border-red-300 text-red-600"
                  : ""
              }
            >
              {order.status}
            </Badge>
          </div>
        </CardHeader>

        <CardContent className="p-6 space-y-5">
          {error && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
              {error}
            </div>
          )}

          {order.status === "PAID" ? (
            <div className="flex flex-col items-center gap-3 py-6 text-center">
              <CheckCircle2 className="h-12 w-12 text-[#006c49]" />
              <h2 className="text-base font-bold text-slate-900">Thanh toán thành công!</h2>
              <p className="text-xs text-slate-600">
                Đã kích hoạt <strong>{order.itemName}</strong> ({money(order.amount)}). Lượt sử dụng đã được cộng vào tài khoản của bạn.
              </p>
              <div className="flex gap-2 pt-2">
                <Link href="/billing">
                  <Button className="bg-[#006c49] text-white hover:bg-[#00563a]">Xem số dư lượt</Button>
                </Link>
                <Link href="/dashboard">
                  <Button variant="outline">Về Dashboard</Button>
                </Link>
              </div>
            </div>
          ) : order.status === "FAILED" || order.status === "EXPIRED" || remainingMs <= 0 ? (
            <div className="flex flex-col items-center gap-3 py-6 text-center">
              <XCircle className="h-12 w-12 text-rose-500" />
              <h2 className="text-base font-bold text-slate-900">
                {order.status === "FAILED" ? "Giao dịch thất bại" : "Đơn thanh toán đã hết hạn"}
              </h2>
              <p className="text-xs text-slate-600">
                Vui lòng quay lại trang Gói cước để tạo đơn thanh toán mới.
              </p>
              <Link href="/billing">
                <Button variant="outline">Tạo đơn mới</Button>
              </Link>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-6 md:grid-cols-2 items-center">
              <div className="flex flex-col items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 p-4">
                {order.qrImageUrl ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={order.qrImageUrl}
                    alt="Mã QR thanh toán VNPay / VietQR"
                    className="w-60 max-w-full rounded-lg border border-white bg-white shadow-xs"
                  />
                ) : (
                  <div className="flex h-52 w-52 items-center justify-center text-xs text-slate-400">
                    Không có ảnh QR
                  </div>
                )}
                <div className="flex items-center gap-1.5 text-xs font-medium text-amber-700">
                  <Clock className="h-3.5 w-3.5" />
                  Hết hạn sau: <span className="font-mono font-bold">{formatCountdown(remainingMs)}</span>
                </div>
              </div>

              <div className="space-y-3 text-xs">
                <div className="rounded-xl border border-slate-200 p-4 space-y-2">
                  <div className="flex justify-between">
                    <span className="text-slate-500">Sản phẩm</span>
                    <span className="font-semibold text-slate-900">{order.itemName}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500">Số tiền</span>
                    <span className="text-base font-bold text-[#006c49]">{money(order.amount)}</span>
                  </div>
                  <div className="border-t pt-2 flex justify-between">
                    <span className="text-slate-500">Ngân hàng</span>
                    <span className="font-semibold text-slate-800">
                      {order.bankCode === "MB" ? "MBBank (Quân Đội)" : order.bankCode || "MBBank"}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500">Số tài khoản</span>
                    <span className="font-mono font-semibold text-slate-900">{order.bankAccountNo}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500">Chủ tài khoản</span>
                    <span className="font-semibold text-slate-900">{order.bankAccountName}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500">Nội dung CK</span>
                    <span className="font-mono font-semibold text-slate-900">{order.txnRef}</span>
                  </div>
                </div>

                {order.mock && isPending && (
                  <div className="space-y-2 rounded-xl border border-emerald-200 bg-emerald-50/60 p-3">
                    <p className="text-[11px] text-emerald-900">
                      Hệ thống đang ở chế độ thanh toán giả lập. Bấm nút bên dưới để hoàn tất thanh toán ngay mà không cần chuyển khoản thật.
                    </p>
                    <div className="flex flex-wrap gap-2">
                      <Button
                        className="flex-1 bg-[#006c49] text-white hover:bg-[#00563a]"
                        disabled={pay.isPending}
                        onClick={() => pay.mutate(true)}
                      >
                        {pay.isPending ? "Đang xác nhận..." : "Thanh toán"}
                      </Button>
                      <Button
                        variant="outline"
                        disabled={pay.isPending}
                        onClick={() => pay.mutate(false)}
                      >
                        Giả lập thất bại
                      </Button>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}