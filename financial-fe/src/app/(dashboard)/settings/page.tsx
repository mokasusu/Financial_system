"use client";

import { useState, useEffect } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { industryService } from "@/features/industry/services";
import { useIsAdmin } from "@/features/auth/roles";
import { useLoanApplicationStore } from "@/stores/loan-application-store";
import {
  useRatioThresholds,
  RatioThresholdConfig,
} from "@/features/dashboard/threshold-store";
import {
  IndustryThresholdTable,
  validateThresholdConfigs,
} from "@/features/industry/components/industry-threshold-table";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  X,
  Save,
  AlertCircle,
  CheckCircle2,
  RotateCcw,
  Building2,
  Plus,
  Loader2,
  Lock,
} from "lucide-react";

export default function SettingsPage() {
  const isAdmin = useIsAdmin();
  const queryClient = useQueryClient();
  const activeLoan = useLoanApplicationStore((state) => state.activeLoanApplication);

  const [selectedGroupId, setSelectedGroupId] = useState<number | null>(
    activeLoan?.industryGroupId ?? null
  );
  const [isNewGroupOpen, setIsNewGroupOpen] = useState(false);
  const [newGroupForm, setNewGroupForm] = useState({
    groupCode: "",
    groupName: "",
    baseGroupCode: "GENERAL",
  });
  const [isCreatingGroup, setIsCreatingGroup] = useState(false);

  const { data: industryGroups = [] } = useQuery({
    queryKey: ["industry-groups-settings"],
    queryFn: () => industryService.getGroups(false),
  });

  useEffect(() => {
    if (!selectedGroupId && industryGroups.length > 0) {
      setSelectedGroupId(activeLoan?.industryGroupId || industryGroups[0].id);
    }
  }, [selectedGroupId, industryGroups, activeLoan?.industryGroupId]);

  const { thresholds, updateAllThresholds, resetToDefault } =
    useRatioThresholds(selectedGroupId);
  const [localConfigs, setLocalConfigs] = useState<RatioThresholdConfig[]>(thresholds);
  const [isDirty, setIsDirty] = useState(false);
  const [isSavingThresholds, setIsSavingThresholds] = useState(false);

  const [notification, setNotification] = useState<{
    type: "success" | "error";
    message: string;
  } | null>(null);

  useEffect(() => {
    setLocalConfigs(thresholds);
    setIsDirty(false);
  }, [thresholds]);

  const handleConfigValueChange = (
    code: string,
    field: "safeThreshold" | "warningThreshold" | "industryBenchmark",
    value: number
  ) => {
    if (!isAdmin) return;
    setLocalConfigs((prev) =>
      prev.map((c) => (c.code === code ? { ...c, [field]: value } : c))
    );
    setIsDirty(true);
    setNotification(null);
  };

  const handleToggleKeyRatio = (code: string) => {
    if (!isAdmin) return;
    const currentSelected = localConfigs.filter((c) => c.isKeyRatio);
    const target = localConfigs.find((c) => c.code === code);
    if (!target) return;

    if (!target.isKeyRatio && currentSelected.length >= 8) {
      setNotification({
        type: "error",
        message:
          "Biểu đồ so sánh tối đa 8 chỉ số. Vui lòng bỏ chọn một chỉ số khác trước khi chọn thêm.",
      });
      return;
    }

    setLocalConfigs((prev) =>
      prev.map((c) => (c.code === code ? { ...c, isKeyRatio: !c.isKeyRatio } : c))
    );
    setIsDirty(true);
    setNotification(null);
  };

  const handleSaveAllThresholds = async () => {
    if (!isAdmin || !selectedGroupId) return;

    const validationError = validateThresholdConfigs(localConfigs);
    if (validationError) {
      setNotification({ type: "error", message: validationError });
      return;
    }

    try {
      setIsSavingThresholds(true);
      await updateAllThresholds(localConfigs, selectedGroupId);
      setIsDirty(false);
      const selectedGroup = industryGroups.find((g) => g.id === selectedGroupId);
      setNotification({
        type: "success",
        message: `Đã lưu bộ ngưỡng cho nhóm ngành "${selectedGroup?.groupName || ""}".`,
      });
    } catch (err: unknown) {
      setNotification({
        type: "error",
        message:
          (err as { message?: string })?.message || "Lưu cấu hình ngưỡng ngành thất bại.",
      });
    } finally {
      setIsSavingThresholds(false);
    }
  };

  const handleResetToDefault = async () => {
    if (!isAdmin || !selectedGroupId) return;
    try {
      setIsSavingThresholds(true);
      await resetToDefault(selectedGroupId);
      setIsDirty(false);
      const selectedGroup = industryGroups.find((g) => g.id === selectedGroupId);
      setNotification({
        type: "success",
        message: `Đã khôi phục ngưỡng mặc định cho nhóm ngành "${selectedGroup?.groupName || ""}".`,
      });
    } catch (err: unknown) {
      setNotification({
        type: "error",
        message:
          (err as { message?: string })?.message || "Khôi phục ngưỡng chuẩn thất bại.",
      });
    } finally {
      setIsSavingThresholds(false);
    }
  };

  const handleCreateIndustryGroup = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isAdmin || !newGroupForm.groupCode.trim() || !newGroupForm.groupName.trim()) return;
    try {
      setIsCreatingGroup(true);
      const created = await industryService.createGroup({
        groupCode: newGroupForm.groupCode.trim().toUpperCase(),
        groupName: newGroupForm.groupName.trim(),
        baseGroupCode: newGroupForm.baseGroupCode,
      });
      await queryClient.invalidateQueries({ queryKey: ["industry-groups-settings"] });
      await queryClient.invalidateQueries({ queryKey: ["industry-groups-active"] });
      setSelectedGroupId(created.id);
      setIsNewGroupOpen(false);
      setNewGroupForm({
        groupCode: "",
        groupName: "",
        baseGroupCode: "GENERAL",
      });
      setNotification({
        type: "success",
        message: `Đã thêm nhóm ngành "${created.groupName}".`,
      });
    } catch (err: unknown) {
      setNotification({
        type: "error",
        message:
          (err as { message?: string })?.message || "Tạo nhóm ngành mới thất bại.",
      });
    } finally {
      setIsCreatingGroup(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto space-y-4 pb-10">
      {/* Thanh công cụ gọn: Chọn Nhóm ngành + Thêm ngành + Khôi phục + Lưu */}
      <div className="bg-white rounded-xl border border-slate-200 p-3.5 shadow-2xs space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2 flex-wrap flex-1">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 shrink-0">
              <Building2 className="h-4 w-4 text-[#006c49]" />
              <span>Nhóm ngành:</span>
            </div>

            <select
              value={selectedGroupId ?? ""}
              onChange={(e) => {
                setSelectedGroupId(Number(e.target.value));
                setNotification(null);
              }}
              className="h-9 min-w-[230px] rounded-lg border border-slate-200 bg-slate-50/80 px-3 text-xs font-bold text-slate-900 focus:outline-none focus:ring-1 focus:ring-[#006c49] cursor-pointer"
            >
              {industryGroups.map((group) => (
                <option key={group.id} value={group.id}>
                  {group.groupName}
                </option>
              ))}
            </select>

            {isAdmin && (
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => setIsNewGroupOpen(!isNewGroupOpen)}
                className="h-9 text-xs font-semibold border-slate-200 text-[#006c49] hover:bg-emerald-50 gap-1"
              >
                <Plus className="h-3.5 w-3.5" />
                Thêm ngành
              </Button>
            )}
          </div>

          {isAdmin ? (
            <div className="flex items-center gap-2 self-end sm:self-center shrink-0">
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={isSavingThresholds}
                onClick={handleResetToDefault}
                className="text-xs h-9 gap-1.5 text-slate-600 border-slate-200 hover:bg-slate-50"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Mặc định
              </Button>

              <Button
                type="button"
                size="sm"
                disabled={isSavingThresholds}
                onClick={handleSaveAllThresholds}
                className={`text-xs h-9 font-bold gap-1.5 px-4 text-white shadow-2xs transition-colors ${isDirty
                    ? "bg-amber-600 hover:bg-amber-700"
                    : "bg-[#006c49] hover:bg-[#005237]"
                  }`}
              >
                {isSavingThresholds ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Save className="h-3.5 w-3.5" />
                )}
                {isDirty ? "Lưu thay đổi *" : "Lưu"}
              </Button>
            </div>
          ) : (
            <div className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-[11px] font-medium text-slate-600 self-end sm:self-center shrink-0">
              <Lock className="h-3.5 w-3.5 text-slate-400 shrink-0" />
              <span>Chế độ chỉ xem · Chỉ quản trị viên được sửa ngưỡng ngành</span>
            </div>
          )}
        </div>

        {/* Form gọn khi bấm + Thêm ngành */}
        {isAdmin && isNewGroupOpen && (
          <form
            onSubmit={handleCreateIndustryGroup}
            className="pt-3 border-t border-slate-100 grid grid-cols-1 sm:grid-cols-4 gap-2.5 items-end"
          >
            <div className="space-y-1">
              <label className="text-[11px] font-semibold text-slate-600">
                Mã ngành *
              </label>
              <Input
                required
                placeholder="VD: HEALTHCARE"
                value={newGroupForm.groupCode}
                onChange={(e) =>
                  setNewGroupForm({ ...newGroupForm, groupCode: e.target.value })
                }
                className="h-8 text-xs font-mono"
              />
            </div>

            <div className="space-y-1">
              <label className="text-[11px] font-semibold text-slate-600">
                Tên nhóm ngành *
              </label>
              <Input
                required
                placeholder="VD: Dược phẩm & Y tế"
                value={newGroupForm.groupName}
                onChange={(e) =>
                  setNewGroupForm({ ...newGroupForm, groupName: e.target.value })
                }
                className="h-8 text-xs"
              />
            </div>

            <div className="space-y-1">
              <label className="text-[11px] font-semibold text-slate-600">
                Sao chép ngưỡng từ
              </label>
              <select
                value={newGroupForm.baseGroupCode}
                onChange={(e) =>
                  setNewGroupForm({ ...newGroupForm, baseGroupCode: e.target.value })
                }
                className="w-full h-8 rounded-md border border-slate-200 bg-white px-2 text-xs"
              >
                {industryGroups.map((g) => (
                  <option key={g.groupCode} value={g.groupCode}>
                    {g.groupName}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex gap-1.5">
              <Button
                type="submit"
                size="sm"
                disabled={isCreatingGroup}
                className="h-8 text-xs font-bold bg-[#006c49] hover:bg-[#00563a] text-white flex-1"
              >
                {isCreatingGroup ? "Đang tạo..." : "Tạo ngành"}
              </Button>
              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={() => setIsNewGroupOpen(false)}
                className="h-8 text-xs px-2.5 text-slate-500"
              >
                Hủy
              </Button>
            </div>
          </form>
        )}
      </div>

      {/* Thông báo phản hồi gọn */}
      {notification && (
        <div
          className={`px-3.5 py-2.5 rounded-xl border flex items-center gap-2 text-xs ${notification.type === "success"
              ? "bg-emerald-50 border-emerald-200 text-emerald-900"
              : "bg-rose-50 border-rose-200 text-rose-800"
            }`}
        >
          {notification.type === "success" ? (
            <CheckCircle2 className="h-4 w-4 text-[#006c49] shrink-0" />
          ) : (
            <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
          )}
          <span className="font-medium flex-1">{notification.message}</span>
          <button
            type="button"
            onClick={() => setNotification(null)}
            className="text-slate-400 hover:text-slate-600"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Bảng 14 chỉ số tối giản theo 4 nhóm */}
      <IndustryThresholdTable
        configs={localConfigs}
        onValueChange={handleConfigValueChange}
        onToggleKeyRatio={handleToggleKeyRatio}
        readOnly={!isAdmin}
      />
    </div>
  );
}
