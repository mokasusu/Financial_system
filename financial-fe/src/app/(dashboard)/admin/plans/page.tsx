"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AdminGuard } from "@/features/admin/components/admin-guard";
import { adminService } from "@/features/admin/services";
import type {
  AdminCreditPack,
  AdminPlan,
  CreditPackUpsertPayload,
  PlanUpsertPayload,
} from "@/features/admin/types";
import { FEATURE_LABELS, type UsageFeature } from "@/features/billing/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

const money = (v: number) => new Intl.NumberFormat("vi-VN").format(v) + " đ";
const errMsg = (e: unknown) => (e as { message?: string })?.message || "Có lỗi xảy ra";

const EMPTY_PLAN: PlanUpsertPayload = {
  code: "",
  name: "",
  description: "",
  price: 0,
  billingCycle: "MONTHLY",
  ocrQuota: 0,
  aiQuota: 0,
  exportQuota: 0,
  active: true,
  sortOrder: 0,
};

const EMPTY_PACK: CreditPackUpsertPayload = {
  code: "",
  name: "",
  feature: "OCR",
  quantity: 10,
  price: 0,
  active: true,
  sortOrder: 0,
};

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
      {label}
      {children}
    </label>
  );
}

const selectClass = "h-9 rounded-lg border border-slate-200 bg-white px-2 text-sm";

function PlanSection() {
  const qc = useQueryClient();
  const { data: plans = [], isLoading } = useQuery({ queryKey: ["admin", "plans"], queryFn: adminService.listPlans });
  const [editingId, setEditingId] = useState<number | "new" | null>(null);
  const [form, setForm] = useState<PlanUpsertPayload>(EMPTY_PLAN);
  const [error, setError] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: () =>
      editingId === "new" ? adminService.createPlan(form) : adminService.updatePlan(editingId as number, form),
    onSuccess: () => {
      setEditingId(null);
      setError(null);
      void qc.invalidateQueries({ queryKey: ["admin", "plans"] });
    },
    onError: (e) => setError(errMsg(e)),
  });

  const toggle = useMutation({
    mutationFn: (p: AdminPlan) => adminService.setPlanActive(p.id, !p.active),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["admin", "plans"] }),
    onError: (e) => setError(errMsg(e)),
  });

  const startEdit = (p: AdminPlan) => {
    setEditingId(p.id);
    setError(null);
    setForm({
      name: p.name,
      description: p.description ?? "",
      price: p.price,
      billingCycle: p.billingCycle,
      ocrQuota: p.ocrQuota,
      aiQuota: p.aiQuota,
      exportQuota: p.exportQuota,
      active: p.active,
      sortOrder: p.sortOrder,
    });
  };

  const num = (v: string) => (v === "" ? 0 : Number(v));

  return (
    <Card className="bg-white shadow-xs">
      <CardHeader className="flex-row items-center justify-between border-b border-slate-100">
        <CardTitle className="text-sm font-semibold">Gói cước (tháng / năm)</CardTitle>
        <Button
          size="sm"
          onClick={() => {
            setEditingId("new");
            setForm(EMPTY_PLAN);
            setError(null);
          }}
        >
          + Thêm gói
        </Button>
      </CardHeader>
      <CardContent className="space-y-4 p-4">
        {editingId !== null && (
          <div className="grid grid-cols-2 gap-3 rounded-xl border border-emerald-200 bg-emerald-50/40 p-4 md:grid-cols-4">
            {editingId === "new" && (
              <Field label="Mã gói (A-Z, 0-9, _)">
                <Input value={form.code ?? ""} onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} />
              </Field>
            )}
            <Field label="Tên gói">
              <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </Field>
            <Field label="Giá (VND)">
              <Input type="number" min={0} value={form.price} onChange={(e) => setForm({ ...form, price: num(e.target.value) })} />
            </Field>
            <Field label="Chu kỳ">
              <select
                className={selectClass}
                value={form.billingCycle}
                onChange={(e) => setForm({ ...form, billingCycle: e.target.value as "MONTHLY" | "YEARLY" })}
              >
                <option value="MONTHLY">Tháng</option>
                <option value="YEARLY">Năm</option>
              </select>
            </Field>
            <Field label="Lượt OCR / kỳ">
              <Input type="number" min={0} value={form.ocrQuota} onChange={(e) => setForm({ ...form, ocrQuota: num(e.target.value) })} />
            </Field>
            <Field label="Lượt AI / kỳ">
              <Input type="number" min={0} value={form.aiQuota} onChange={(e) => setForm({ ...form, aiQuota: num(e.target.value) })} />
            </Field>
            <Field label="Lượt xuất tờ trình / kỳ">
              <Input type="number" min={0} value={form.exportQuota} onChange={(e) => setForm({ ...form, exportQuota: num(e.target.value) })} />
            </Field>
            <Field label="Thứ tự hiển thị">
              <Input type="number" value={form.sortOrder} onChange={(e) => setForm({ ...form, sortOrder: num(e.target.value) })} />
            </Field>
            <div className="col-span-2 md:col-span-4">
              <Field label="Mô tả">
                <Input value={form.description ?? ""} onChange={(e) => setForm({ ...form, description: e.target.value })} />
              </Field>
            </div>
            <div className="col-span-2 flex items-center gap-3 md:col-span-4">
              <Button size="sm" disabled={save.isPending || !form.name.trim()} onClick={() => save.mutate()}>
                {save.isPending ? "Đang lưu..." : "Lưu"}
              </Button>
              <Button size="sm" variant="outline" onClick={() => setEditingId(null)}>
                Hủy
              </Button>
              <span className="text-[11px] text-slate-500">
                Thay đổi giá/lượt chỉ áp dụng cho lần đăng ký mới; gói đang chạy giữ nguyên.
              </span>
            </div>
          </div>
        )}
        {error && <p className="text-xs text-red-600">{error}</p>}

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-slate-500">
              <tr className="border-b">
                <th className="py-2">Mã</th>
                <th>Tên</th>
                <th>Giá</th>
                <th>Chu kỳ</th>
                <th>OCR</th>
                <th>AI</th>
                <th>Xuất</th>
                <th>Trạng thái</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr>
                  <td colSpan={9} className="py-4 text-slate-400">Đang tải...</td>
                </tr>
              )}
              {plans.map((p) => (
                <tr key={p.id} className="border-b last:border-0">
                  <td className="py-2 font-mono">{p.code}</td>
                  <td className="font-medium text-slate-800">{p.name}</td>
                  <td>{money(p.price)}</td>
                  <td>{p.billingCycle === "MONTHLY" ? "Tháng" : "Năm"}</td>
                  <td>{p.ocrQuota}</td>
                  <td>{p.aiQuota}</td>
                  <td>{p.exportQuota}</td>
                  <td>
                    <Badge variant={p.active ? "default" : "outline"}>{p.active ? "Đang bán" : "Đã ẩn"}</Badge>
                  </td>
                  <td className="space-x-2 whitespace-nowrap text-right">
                    <Button size="xs" variant="outline" onClick={() => startEdit(p)}>Sửa</Button>
                    <Button size="xs" variant="outline" disabled={toggle.isPending} onClick={() => toggle.mutate(p)}>
                      {p.active ? "Ẩn" : "Hiện"}
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}

function PackSection() {
  const qc = useQueryClient();
  const { data: packs = [], isLoading } = useQuery({ queryKey: ["admin", "packs"], queryFn: adminService.listPacks });
  const [editingId, setEditingId] = useState<number | "new" | null>(null);
  const [form, setForm] = useState<CreditPackUpsertPayload>(EMPTY_PACK);
  const [error, setError] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: () =>
      editingId === "new" ? adminService.createPack(form) : adminService.updatePack(editingId as number, form),
    onSuccess: () => {
      setEditingId(null);
      setError(null);
      void qc.invalidateQueries({ queryKey: ["admin", "packs"] });
    },
    onError: (e) => setError(errMsg(e)),
  });

  const toggle = useMutation({
    mutationFn: (p: AdminCreditPack) => adminService.setPackActive(p.id, !p.active),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["admin", "packs"] }),
    onError: (e) => setError(errMsg(e)),
  });

  const startEdit = (p: AdminCreditPack) => {
    setEditingId(p.id);
    setError(null);
    setForm({
      name: p.name,
      feature: p.feature,
      quantity: p.quantity,
      price: p.price,
      active: p.active,
      sortOrder: p.sortOrder,
    });
  };

  const num = (v: string) => (v === "" ? 0 : Number(v));

  return (
    <Card className="bg-white shadow-xs">
      <CardHeader className="flex-row items-center justify-between border-b border-slate-100">
        <CardTitle className="text-sm font-semibold">Gói lượt lẻ (không hết hạn)</CardTitle>
        <Button
          size="sm"
          onClick={() => {
            setEditingId("new");
            setForm(EMPTY_PACK);
            setError(null);
          }}
        >
          + Thêm gói lượt
        </Button>
      </CardHeader>
      <CardContent className="space-y-4 p-4">
        {editingId !== null && (
          <div className="grid grid-cols-2 gap-3 rounded-xl border border-emerald-200 bg-emerald-50/40 p-4 md:grid-cols-4">
            {editingId === "new" && (
              <Field label="Mã (A-Z, 0-9, _)">
                <Input value={form.code ?? ""} onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} />
              </Field>
            )}
            <Field label="Tên">
              <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </Field>
            <Field label="Tính năng">
              <select
                className={selectClass}
                value={form.feature}
                onChange={(e) => setForm({ ...form, feature: e.target.value as UsageFeature })}
              >
                {(Object.keys(FEATURE_LABELS) as UsageFeature[]).map((f) => (
                  <option key={f} value={f}>{FEATURE_LABELS[f]}</option>
                ))}
              </select>
            </Field>
            <Field label="Số lượt">
              <Input type="number" min={1} value={form.quantity} onChange={(e) => setForm({ ...form, quantity: num(e.target.value) })} />
            </Field>
            <Field label="Giá (VND)">
              <Input type="number" min={0} value={form.price} onChange={(e) => setForm({ ...form, price: num(e.target.value) })} />
            </Field>
            <Field label="Thứ tự hiển thị">
              <Input type="number" value={form.sortOrder} onChange={(e) => setForm({ ...form, sortOrder: num(e.target.value) })} />
            </Field>
            <div className="col-span-2 flex items-center gap-3 md:col-span-4">
              <Button size="sm" disabled={save.isPending || !form.name.trim()} onClick={() => save.mutate()}>
                {save.isPending ? "Đang lưu..." : "Lưu"}
              </Button>
              <Button size="sm" variant="outline" onClick={() => setEditingId(null)}>
                Hủy
              </Button>
            </div>
          </div>
        )}
        {error && <p className="text-xs text-red-600">{error}</p>}

        <table className="w-full text-left text-xs">
          <thead className="text-slate-500">
            <tr className="border-b">
              <th className="py-2">Mã</th>
              <th>Tên</th>
              <th>Tính năng</th>
              <th>Số lượt</th>
              <th>Giá</th>
              <th>Trạng thái</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {isLoading && (
              <tr>
                <td colSpan={7} className="py-4 text-slate-400">Đang tải...</td>
              </tr>
            )}
            {packs.map((p) => (
              <tr key={p.id} className="border-b last:border-0">
                <td className="py-2 font-mono">{p.code}</td>
                <td className="font-medium text-slate-800">{p.name}</td>
                <td>{FEATURE_LABELS[p.feature]}</td>
                <td>{p.quantity}</td>
                <td>{money(p.price)}</td>
                <td>
                  <Badge variant={p.active ? "default" : "outline"}>{p.active ? "Đang bán" : "Đã ẩn"}</Badge>
                </td>
                <td className="space-x-2 whitespace-nowrap text-right">
                  <Button size="xs" variant="outline" onClick={() => startEdit(p)}>Sửa</Button>
                  <Button size="xs" variant="outline" disabled={toggle.isPending} onClick={() => toggle.mutate(p)}>
                    {p.active ? "Ẩn" : "Hiện"}
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </CardContent>
    </Card>
  );
}

export default function AdminPlansPage() {
  return (
    <AdminGuard>
      <div className="mx-auto max-w-6xl space-y-6">
        <div>
          <h1 className="text-lg font-bold text-slate-900">Quản lý gói cước & lượt sử dụng</h1>
          <p className="text-xs text-slate-500">
            Thiết lập giá, chu kỳ và số lượt OCR / AI / xuất tờ trình cho từng gói, cùng các gói lượt lẻ.
          </p>
        </div>
        <PlanSection />
        <PackSection />
      </div>
    </AdminGuard>
  );
}