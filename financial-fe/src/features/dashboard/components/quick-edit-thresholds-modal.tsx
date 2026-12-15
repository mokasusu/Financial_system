"use client";

import { useState, useEffect } from "react";
import {
  useRatioThresholds,
  RatioThresholdConfig,
} from "../threshold-store";
import {
  IndustryThresholdTable,
  validateThresholdConfigs,
} from "@/features/industry/components/industry-threshold-table";
import { useIsAdmin } from "@/features/auth/roles";
import { Button } from "@/components/ui/button";
import {
  X,
  SlidersHorizontal,
  RotateCcw,
  Save,
  AlertCircle,
  Check,
  Loader2,
} from "lucide-react";

interface QuickEditThresholdsModalProps {
  isOpen: boolean;
  onClose: () => void;
  initialTab?: "kpi" | "key8" | "matrix14";
}

export function QuickEditThresholdsModal({
  isOpen,
  onClose,
}: QuickEditThresholdsModalProps) {
  const isAdmin = useIsAdmin();
  const { thresholds, industryGroupName, updateAllThresholds, resetToDefault } =
    useRatioThresholds();
  const [localConfigs, setLocalConfigs] = useState<RatioThresholdConfig[]>(thresholds);
  const [isSaved, setIsSaved] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (isOpen) {
      setLocalConfigs(thresholds);
      setIsSaved(false);
      setErrorMessage(null);
    }
  }, [isOpen, thresholds]);

  if (!isOpen || !isAdmin) return null;

  const handleValueChange = (
    code: string,
    field: "safeThreshold" | "warningThreshold" | "industryBenchmark",
    val: number
  ) => {
    setLocalConfigs((prev) =>
      prev.map((item) => (item.code === code ? { ...item, [field]: val } : item))
    );
    setIsSaved(false);
    setErrorMessage(null);
  };

  const handleToggleKeyRatio = (code: string) => {
    const currentSelected = localConfigs.filter((c) => c.isKeyRatio);
    const target = localConfigs.find((c) => c.code === code);
    if (!target) return;

    if (!target.isKeyRatio && currentSelected.length >= 8) {
      setErrorMessage(
        "Biểu đồ so sánh tối đa 8 chỉ số. Vui lòng bỏ chọn một chỉ số khác trước khi chọn thêm."
      );
      return;
    }

    setLocalConfigs((prev) =>
      prev.map((c) => (c.code === code ? { ...c, isKeyRatio: !c.isKeyRatio } : c))
    );
    setIsSaved(false);
    setErrorMessage(null);
  };

  const handleSave = async () => {
    const validationError = validateThresholdConfigs(localConfigs);
    if (validationError) {
      setErrorMessage(validationError);
      return;
    }

    try {
      setIsSaving(true);
      setErrorMessage(null);
      await updateAllThresholds(localConfigs);
      setIsSaved(true);
      setTimeout(() => {
        onClose();
      }, 500);
    } catch (err: unknown) {
      setErrorMessage(
        (err as { message?: string })?.message || "Lưu cấu hình ngưỡng ngành thất bại."
      );
    } finally {
      setIsSaving(false);
    }
  };

  const handleReset = async () => {
    try {
      setIsSaving(true);
      setErrorMessage(null);
      await resetToDefault();
      setIsSaved(true);
    } catch (err: unknown) {
      setErrorMessage(
        (err as { message?: string })?.message || "Khôi phục ngưỡng chuẩn ngành thất bại."
      );
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-slate-900/60 backdrop-blur-xs animate-in fade-in">
      <div className="relative w-full max-w-4xl max-h-[88vh] bg-white rounded-2xl shadow-2xl border border-slate-200 flex flex-col overflow-hidden animate-in zoom-in-95 duration-200">
        {/* Header gọn */}
        <div className="px-4 py-3 border-b border-slate-100 flex items-center justify-between bg-slate-50/70">
          <div className="flex items-center gap-2.5">
            <div className="h-8 w-8 rounded-lg bg-emerald-100/80 text-[#006c49] flex items-center justify-center">
              <SlidersHorizontal className="h-4 w-4" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-slate-900">
                Ngưỡng chỉ số ngành: {industryGroupName}
              </h3>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="sm"
              disabled={isSaving}
              onClick={handleReset}
              className="text-xs h-8 text-slate-500 hover:text-slate-800 gap-1"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Mặc định
            </Button>

            <button
              onClick={onClose}
              className="h-8 w-8 rounded-lg flex items-center justify-center text-slate-400 hover:text-slate-600 hover:bg-slate-200/50 transition-colors"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Error message */}
        {errorMessage && (
          <div className="px-4 py-2 bg-rose-50 border-b border-rose-100 text-rose-700 text-xs flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}

        {/* Body */}
        <div className="p-4 flex-1 overflow-y-auto bg-slate-50/40">
          <IndustryThresholdTable
            configs={localConfigs}
            onValueChange={handleValueChange}
            onToggleKeyRatio={handleToggleKeyRatio}
            compact
          />
        </div>

        {/* Footer */}
        <div className="px-4 py-3 border-t border-slate-100 bg-white flex items-center justify-between">
          <div className="text-xs text-slate-500">
            {isSaved && (
              <span className="text-emerald-700 font-semibold flex items-center gap-1">
                <Check className="h-3.5 w-3.5" /> Đã lưu ngưỡng ngành thành công!
              </span>
            )}
          </div>

          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={onClose} className="text-xs h-8">
              Đóng
            </Button>
            <Button
              size="sm"
              disabled={isSaving}
              onClick={handleSave}
              className="text-xs h-8 font-bold gap-1.5 bg-[#006c49] hover:bg-[#005237] text-white px-4"
            >
              {isSaving ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Save className="h-3.5 w-3.5" />
              )}
              {isSaving ? "Đang lưu..." : "Lưu"}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
