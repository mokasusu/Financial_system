"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AdminGuard } from "@/features/admin/components/admin-guard";
import { adminService } from "@/features/admin/services";
import { FEATURE_LABELS } from "@/features/billing/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Download } from "lucide-react";

const money = (v: number) => new Intl.NumberFormat("vi-VN").format(v) + " đ";
const fmt = (s?: string | null) => (s ? new Date(s).toLocaleString("vi-VN") : "—");
const selectClass = "h-8 rounded-lg border border-slate-200 bg-white px-2 text-xs";

function isoDateDaysAgo(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() - days);
  return d.toISOString().slice(0, 10);
}

function RevenueContent() {
  const [mockFilter, setMockFilter] = useState<"ALL" | "MOCK" | "REAL">("ALL");
  const [range, setRange] = useState<"30d" | "90d" | "all">("30d");
  const [chartMode, setChartMode] = useState<"daily" | "monthly">("daily");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [page, setPage] = useState(0);
  const [exporting, setExporting] = useState(false);

  const dateParams = useMemo(() => {
    if (range === "all") return {};
    return {
      from: isoDateDaysAgo(range === "30d" ? 30 : 90),
      to: new Date().toISOString().slice(0, 10),
    };
  }, [range]);

  const { data: summary, isLoading } = useQuery({
    queryKey: ["admin", "revenue", "summary", mockFilter, range],
    queryFn: () => adminService.getRevenueSummary({ mockFilter, ...dateParams }),
  });

  const { data: ordersPage } = useQuery({
    queryKey: ["admin", "revenue", "orders", mockFilter, statusFilter, page],
    queryFn: () =>
      adminService.listRevenueOrders({
        mockFilter,
        status: statusFilter || undefined,
        page,
        size: 15,
      }),
  });

  const chartData = useMemo(() => {
    if (!summary) return [];
    return chartMode === "daily"
      ? summary.dailyRevenue.map((d) => ({ label: d.date, revenue: d.revenue, orders: d.orders }))
      : summary.monthlyRevenue.map((m) => ({ label: m.month, revenue: m.revenue, orders: m.orders }));
  }, [summary, chartMode]);

  const handleExport = async () => {
    try {
      setExporting(true);
      const blob = await adminService.exportRevenueCsv({
        mockFilter,
        status: statusFilter || undefined,
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `revenue-orders-${mockFilter.toLowerCase()}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-bold text-slate-900">Dashboard Doanh thu</h1>
          <p className="text-xs text-slate-500">
            Theo dõi doanh thu gói cước, lượt lẻ, tỷ lệ chuyển đổi và lịch sử giao dịch.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            className={selectClass}
            value={mockFilter}
            onChange={(e) => {
              setPage(0);
              setMockFilter(e.target.value as "ALL" | "MOCK" | "REAL");
            }}
          >
            <option value="ALL">Nguồn: Tất cả</option>
            <option value="MOCK">Chỉ giao dịch giả lập (Mock)</option>
            <option value="REAL">Chỉ giao dịch thật</option>
          </select>
          <select
            className={selectClass}
            value={range}
            onChange={(e) => setRange(e.target.value as "30d" | "90d" | "all")}
          >
            <option value="30d">30 ngày gần nhất</option>
            <option value="90d">90 ngày gần nhất</option>
            <option value="all">Toàn thời gian</option>
          </select>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
        <Card className="bg-white shadow-xs">
          <CardHeader className="pb-1">
            <CardDescription className="text-xs">Tổng doanh thu (PAID)</CardDescription>
            <CardTitle className="text-xl font-bold text-[#006c49]">
              {isLoading ? "..." : money(summary?.totalRevenue ?? 0)}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-[11px] text-slate-500">
            {summary?.paidOrdersCount ?? 0} đơn đã thanh toán
          </CardContent>
        </Card>

        <Card className="bg-white shadow-xs">
          <CardHeader className="pb-1">
            <CardDescription className="text-xs">Gói cước / Lượt lẻ</CardDescription>
            <CardTitle className="text-base font-bold text-slate-900">
              {money(summary?.planRevenue ?? 0)}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-[11px] text-slate-500">
            Lượt lẻ: {money(summary?.creditRevenue ?? 0)}
          </CardContent>
        </Card>

        <Card className="bg-white shadow-xs">
          <CardHeader className="pb-1">
            <CardDescription className="text-xs">Gói đang hoạt động</CardDescription>
            <CardTitle className="text-xl font-bold text-slate-900">
              {summary?.activeSubscriptionsCount ?? 0}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-[11px] text-slate-500">
            Tổng người dùng: {summary?.totalUsersCount ?? 0}
          </CardContent>
        </Card>

        <Card className="bg-white shadow-xs">
          <CardHeader className="pb-1">
            <CardDescription className="text-xs">Chuyển đổi trả phí</CardDescription>
            <CardTitle className="text-xl font-bold text-slate-900">
              {summary?.conversionRatePercent ?? 0}%
            </CardTitle>
          </CardHeader>
          <CardContent className="text-[11px] text-slate-500">
            {summary?.payingUsersCount ?? 0} / {summary?.totalUsersCount ?? 0} user đã mua
          </CardContent>
        </Card>
      </div>

      {/* Revenue chart + By Item */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="bg-white shadow-xs lg:col-span-2">
          <CardHeader className="flex-row items-center justify-between border-b border-slate-100 pb-3">
            <CardTitle className="text-sm font-semibold">Biểu đồ doanh thu</CardTitle>
            <div className="flex gap-1.5">
              <Button
                size="xs"
                variant={chartMode === "daily" ? "default" : "outline"}
                onClick={() => setChartMode("daily")}
              >
                Theo ngày
              </Button>
              <Button
                size="xs"
                variant={chartMode === "monthly" ? "default" : "outline"}
                onClick={() => setChartMode("monthly")}
              >
                Theo tháng
              </Button>
            </div>
          </CardHeader>
          <CardContent className="h-72 p-4">
            {chartData.length === 0 ? (
              <div className="flex h-full items-center justify-center text-xs text-slate-400">
                Chưa có dữ liệu doanh thu trong khoảng thời gian đã chọn.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `${Math.round(Number(v) / 1000)}k`} />
                  <Tooltip formatter={(v) => money(Number(v))} />
                  <Bar dataKey="revenue" name="Doanh thu" fill="#006c49" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        <Card className="bg-white shadow-xs">
          <CardHeader className="border-b border-slate-100 pb-3">
            <CardTitle className="text-sm font-semibold">Theo gói / lượt lẻ</CardTitle>
          </CardHeader>
          <CardContent className="p-4 space-y-2 text-xs">
            {(summary?.byItem ?? []).length === 0 ? (
              <div className="text-slate-400">Chưa có giao dịch.</div>
            ) : (
              summary!.byItem.map((item) => (
                <div key={`${item.itemType}-${item.itemCode}`} className="flex items-center justify-between border-b pb-2 last:border-0">
                  <div>
                    <div className="font-medium text-slate-800">{item.itemName}</div>
                    <div className="text-[11px] text-slate-400">
                      {item.itemType === "PLAN" ? "Gói" : "Lượt lẻ"} · {item.orders} đơn
                    </div>
                  </div>
                  <div className="font-semibold text-slate-900">{money(item.revenue)}</div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* Feature usage & Top users */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="bg-white shadow-xs">
          <CardHeader className="border-b border-slate-100 pb-3">
            <CardTitle className="text-sm font-semibold">Lượt sử dụng theo tính năng</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-3 gap-3 p-4">
            {summary?.usageByFeature.map((u) => (
              <div key={u.feature} className="rounded-xl border border-slate-200 p-3 text-center">
                <div className="text-[11px] text-slate-500">{FEATURE_LABELS[u.feature]}</div>
                <div className="mt-1 text-xl font-bold text-slate-900">{u.count}</div>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card className="bg-white shadow-xs">
          <CardHeader className="border-b border-slate-100 pb-3">
            <CardTitle className="text-sm font-semibold">Top người dùng chi tiêu cao</CardTitle>
          </CardHeader>
          <CardContent className="p-4 space-y-2 text-xs">
            {(summary?.topUsers ?? []).length === 0 ? (
              <div className="text-slate-400">Chưa có dữ liệu.</div>
            ) : (
              summary!.topUsers.map((u) => (
                <div key={u.userId} className="flex items-center justify-between border-b pb-1.5 last:border-0">
                  <div>
                    <div className="font-medium text-slate-800">{u.fullName || u.email}</div>
                    <div className="text-[11px] text-slate-400">{u.email} · {u.orders} đơn</div>
                  </div>
                  <div className="font-semibold text-[#006c49]">{money(u.totalSpent)}</div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* Orders table */}
      <Card className="bg-white shadow-xs">
        <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <CardTitle className="text-sm font-semibold">Danh sách giao dịch</CardTitle>
          <div className="flex items-center gap-2">
            <select
              className={selectClass}
              value={statusFilter}
              onChange={(e) => {
                setPage(0);
                setStatusFilter(e.target.value);
              }}
            >
              <option value="">Tất cả trạng thái</option>
              <option value="PAID">PAID</option>
              <option value="PENDING">PENDING</option>
              <option value="FAILED">FAILED</option>
              <option value="EXPIRED">EXPIRED</option>
            </select>
            <Button size="sm" variant="outline" disabled={exporting} onClick={handleExport}>
              <Download className="mr-1.5 h-3.5 w-3.5" />
              {exporting ? "Đang xuất..." : "Xuất CSV"}
            </Button>
          </div>
        </CardHeader>
        <CardContent className="p-0 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b text-slate-500">
              <tr>
                <th className="p-3">Mã đơn</th>
                <th>Người dùng</th>
                <th>Sản phẩm</th>
                <th>Số tiền</th>
                <th>Trạng thái</th>
                <th>Loại</th>
                <th>Thời gian</th>
              </tr>
            </thead>
            <tbody>
              {(ordersPage?.items ?? []).length === 0 ? (
                <tr>
                  <td colSpan={7} className="p-4 text-slate-400">Không có giao dịch nào.</td>
                </tr>
              ) : (
                ordersPage!.items.map((o) => (
                  <tr key={o.id} className="border-b last:border-0">
                    <td className="p-3 font-mono">{o.txnRef}</td>
                    <td>
                      <div className="font-medium text-slate-800">{o.userFullName || o.userEmail}</div>
                      <div className="text-[11px] text-slate-400">{o.userEmail}</div>
                    </td>
                    <td>{o.itemName}</td>
                    <td className="font-semibold">{money(o.amount)}</td>
                    <td>
                      <Badge variant={o.status === "PAID" ? "default" : "outline"}>{o.status}</Badge>
                    </td>
                    <td>
                      <Badge variant="outline">{o.mock ? "Mock" : "Thật"}</Badge>
                    </td>
                    <td>{fmt(o.paidAt || o.createdAt)}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
          {ordersPage && (
            <div className="flex items-center justify-between p-3 text-xs text-slate-500">
              <span>
                Trang {ordersPage.pageNumber + 1}/{Math.max(1, ordersPage.totalPages)} · {ordersPage.totalElements} giao dịch
              </span>
              <div className="space-x-2">
                <Button size="xs" variant="outline" disabled={ordersPage.isFirst} onClick={() => setPage((p) => Math.max(0, p - 1))}>
                  Trước
                </Button>
                <Button size="xs" variant="outline" disabled={ordersPage.isLast} onClick={() => setPage((p) => p + 1)}>
                  Sau
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

export default function AdminRevenuePage() {
  return (
    <AdminGuard>
      <RevenueContent />
    </AdminGuard>
  );
}