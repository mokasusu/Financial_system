"use client";

import { Fragment, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AdminGuard } from "@/features/admin/components/admin-guard";
import { adminService } from "@/features/admin/services";
import type { AdminUser } from "@/features/admin/types";
import type { UserRole, UserStatus } from "@/features/auth/types";
import { FEATURE_LABELS, type UsageFeature } from "@/features/billing/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useAuthStore } from "@/stores/auth-store";

const errMsg = (e: unknown) => (e as { message?: string })?.message || "Có lỗi xảy ra";
const selectClass = "h-8 rounded-lg border border-slate-200 bg-white px-2 text-xs";
const fmt = (s?: string) => (s ? new Date(s).toLocaleString("vi-VN") : "-");

function UserDetailPanel({ userId, onChanged }: { userId: number; onChanged: () => void }) {
  const qc = useQueryClient();
  const meId = useAuthStore((s) => s.user?.id);
  const { data } = useQuery({ queryKey: ["admin", "user", userId], queryFn: () => adminService.getUser(userId) });
  const { data: plans = [] } = useQuery({ queryKey: ["admin", "plans"], queryFn: adminService.listPlans });

  const [planId, setPlanId] = useState<number | "">("");
  const [feature, setFeature] = useState<UsageFeature>("OCR");
  const [qty, setQty] = useState(5);
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);

  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ["admin", "user", userId] });
    onChanged();
  };
  const opts = { onSuccess: refresh, onError: (e: unknown) => setError(errMsg(e)) };

  const role = useMutation({ mutationFn: (r: UserRole) => adminService.updateRole(userId, r), ...opts });
  const status = useMutation({ mutationFn: (s: UserStatus) => adminService.updateStatus(userId, s), ...opts });
  const assign = useMutation({ mutationFn: (id: number) => adminService.assignPlan(userId, id), ...opts });
  const cancel = useMutation({ mutationFn: () => adminService.cancelSubscription(userId), ...opts });
  const adjust = useMutation({
    mutationFn: () => adminService.adjustCredits(userId, { feature, quantity: qty, reason }),
    onSuccess: () => {
      setReason("");
      refresh();
    },
    onError: (e: unknown) => setError(errMsg(e)),
  });

  if (!data) return <div className="p-4 text-xs text-slate-400">Đang tải...</div>;
  const u = data.user;
  const isSelf = meId === u.id;

  return (
    <div className="space-y-4 bg-slate-50 p-4 text-xs">
      {error && <p className="text-red-600">{error}</p>}
      <div className="flex flex-wrap items-center gap-3">
        <span className="font-semibold">Quyền:</span>
        <select
          className={selectClass}
          value={u.role}
          disabled={role.isPending || isSelf}
          onChange={(e) => role.mutate(e.target.value as UserRole)}
        >
          <option value="USER">USER</option>
          <option value="ADMIN">ADMIN</option>
        </select>
        <Button
          size="sm"
          variant="outline"
          disabled={status.isPending || isSelf}
          onClick={() => status.mutate(u.status === "LOCKED" ? "ACTIVE" : "LOCKED")}
        >
          {u.status === "LOCKED" ? "Mở khóa tài khoản" : "Khóa tài khoản"}
        </Button>
        {isSelf && <span className="text-slate-400">(không thể tự đổi quyền/khóa chính mình)</span>}
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <span className="font-semibold">Gói cước:</span>
        <span>{u.billing.subscription ? `${u.billing.subscription.planName} (hết hạn ${fmt(u.billing.subscription.endAt)})` : "Chưa có gói"}</span>
        <select className={selectClass} value={planId} onChange={(e) => setPlanId(e.target.value ? Number(e.target.value) : "")}>
          <option value="">-- Chọn gói để gán --</option>
          {plans.map((p) => (
            <option key={p.id} value={p.id}>{p.name}{p.active ? "" : " (ẩn)"}</option>
          ))}
        </select>
        <Button size="sm" disabled={planId === "" || assign.isPending} onClick={() => planId !== "" && assign.mutate(planId)}>
          Gán gói
        </Button>
        <Button size="sm" variant="outline" disabled={!u.billing.subscription || cancel.isPending} onClick={() => cancel.mutate()}>
          Hủy gói
        </Button>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <span className="font-semibold">Cộng/trừ lượt lẻ:</span>
        <select className={selectClass} value={feature} onChange={(e) => setFeature(e.target.value as UsageFeature)}>
          {(Object.keys(FEATURE_LABELS) as UsageFeature[]).map((f) => (
            <option key={f} value={f}>{FEATURE_LABELS[f]}</option>
          ))}
        </select>
        <Input className="h-8 w-20" type="number" value={qty} onChange={(e) => setQty(Number(e.target.value))} />
        <Input className="h-8 w-64" placeholder="Lý do (bắt buộc)" value={reason} onChange={(e) => setReason(e.target.value)} />
        <Button size="sm" disabled={adjust.isPending || qty === 0 || !reason.trim()} onClick={() => adjust.mutate()}>
          Áp dụng
        </Button>
        <span className="text-slate-400">Số âm để trừ. Mọi thao tác đều được ghi nhật ký.</span>
      </div>

      <div>
        <div className="mb-1 font-semibold">Lịch sử sử dụng gần đây</div>
        {data.recentUsage.length === 0 ? (
          <div className="text-slate-400">Chưa có lượt sử dụng.</div>
        ) : (
          <table className="w-full text-left">
            <thead className="text-slate-500">
              <tr>
                <th>Thời gian</th>
                <th>Tính năng</th>
                <th>Đối tượng</th>
                <th>Nguồn</th>
                <th>Trạng thái</th>
              </tr>
            </thead>
            <tbody>
              {data.recentUsage.map((l) => (
                <tr key={l.id} className="border-t">
                  <td className="py-1">{fmt(l.createdAt)}</td>
                  <td>{FEATURE_LABELS[l.feature]}</td>
                  <td>#{l.refId}</td>
                  <td>{l.source}</td>
                  <td>{l.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

function UsersTable() {
  const qc = useQueryClient();
  const [input, setInput] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(0);
  const [openId, setOpenId] = useState<number | null>(null);

  const { data, isLoading, error } = useQuery({
    queryKey: ["admin", "users", q, page],
    queryFn: () => adminService.listUsers(q, page),
  });

  const rows: AdminUser[] = data?.items ?? [];
  const remaining = (u: AdminUser, f: UsageFeature) => u.billing.features.find((x) => x.feature === f)?.totalRemaining ?? 0;

  return (
    <Card className="bg-white shadow-xs">
      <CardHeader className="flex-row items-center justify-between gap-3 border-b border-slate-100">
        <CardTitle className="text-sm font-semibold">Người dùng</CardTitle>
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            setPage(0);
            setQ(input.trim());
          }}
        >
          <Input className="h-8 w-64" placeholder="Tìm theo tên hoặc email" value={input} onChange={(e) => setInput(e.target.value)} />
          <Button size="sm" type="submit">Tìm</Button>
        </form>
      </CardHeader>
      <CardContent className="p-0">
        {error && <p className="p-4 text-xs text-red-600">{errMsg(error)}</p>}
        <table className="w-full text-left text-xs">
          <thead className="text-slate-500">
            <tr className="border-b">
              <th className="p-3">Người dùng</th>
              <th>Quyền</th>
              <th>Trạng thái</th>
              <th>Gói</th>
              <th>OCR</th>
              <th>AI</th>
              <th>Xuất</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {isLoading && (
              <tr>
                <td colSpan={8} className="p-4 text-slate-400">Đang tải...</td>
              </tr>
            )}
            {rows.map((u) => (
              <Fragment key={u.id}>
                <tr className="border-b">
                  <td className="p-3">
                    <div className="font-medium text-slate-800">{u.fullName}</div>
                    <div className="text-slate-400">{u.email}</div>
                  </td>
                  <td>
                    <Badge variant={u.role === "ADMIN" ? "default" : "outline"}>{u.role}</Badge>
                  </td>
                  <td>
                    <Badge variant="outline" className={u.status === "LOCKED" ? "border-red-300 text-red-600" : ""}>
                      {u.status}
                    </Badge>
                  </td>
                  <td>{u.billing.subscription?.planName ?? "—"}</td>
                  <td>{remaining(u, "OCR")}</td>
                  <td>{remaining(u, "AI")}</td>
                  <td>{remaining(u, "EXPORT")}</td>
                  <td className="pr-3 text-right">
                    <Button size="xs" variant="outline" onClick={() => setOpenId(openId === u.id ? null : u.id)}>
                      {openId === u.id ? "Đóng" : "Quản lý"}
                    </Button>
                  </td>
                </tr>
                {openId === u.id && (
                  <tr key={`d-${u.id}`}>
                    <td colSpan={8} className="p-0">
                      <UserDetailPanel
                        userId={u.id}
                        onChanged={() => void qc.invalidateQueries({ queryKey: ["admin", "users"] })}
                      />
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
        {data && (
          <div className="flex items-center justify-between p-3 text-xs text-slate-500">
            <span>
              Trang {data.pageNumber + 1}/{Math.max(1, data.totalPages)} · {data.totalElements} người dùng
            </span>
            <div className="space-x-2">
              <Button size="xs" variant="outline" disabled={data.isFirst} onClick={() => setPage((p) => Math.max(0, p - 1))}>
                Trước
              </Button>
              <Button size="xs" variant="outline" disabled={data.isLast} onClick={() => setPage((p) => p + 1)}>
                Sau
              </Button>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export default function AdminUsersPage() {
  return (
    <AdminGuard>
      <div className="mx-auto max-w-6xl space-y-6">
        <div>
          <h1 className="text-lg font-bold text-slate-900">Quản lý người dùng & quyền truy cập</h1>
          <p className="text-xs text-slate-500">Phân quyền, khóa/mở tài khoản, gán gói cước và điều chỉnh lượt sử dụng.</p>
        </div>
        <UsersTable />
      </div>
    </AdminGuard>
  );
}