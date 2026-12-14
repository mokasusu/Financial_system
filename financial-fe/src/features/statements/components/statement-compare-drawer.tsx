"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useLoanApplicationStore } from "@/stores/loan-application-store";
import { statementService } from "@/features/statements/services";
import { sortStatementItems } from "@/features/statements/sort-items";
import { useStatementFileUrl } from "@/features/statements/use-statement-file-url";
import { formatFinancialAmount } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  X,
  FileText,
  ExternalLink,
  Search,
  ZoomIn,
  ZoomOut,
  CheckCircle2,
  Cloud,
} from "lucide-react";

export function StatementCompareDrawer() {
  const statementId = useLoanApplicationStore((state) => state.compareDrawerStatementId);
  const closeDrawer = useLoanApplicationStore((state) => state.closeCompareDrawer);
  const fileView = useStatementFileUrl(statementId);

  const [activeTab, setActiveTab] = useState<
    "ALL" | "BALANCE_SHEET" | "INCOME_STATEMENT" | "CASH_FLOW"
  >("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [imageZoom, setImageZoom] = useState(100);

  const { data: statement, isLoading: isMetaLoading } = useQuery({
    queryKey: ["compare-statement-meta", statementId],
    queryFn: () => statementService.getStatementById(statementId!),
    enabled: Boolean(statementId),
  });

  const { data: items = [], isLoading: isItemsLoading } = useQuery({
    queryKey: ["compare-statement-items", statementId],
    queryFn: () => statementService.getItems(statementId!),
    enabled: Boolean(statementId),
  });

  if (!statementId) return null;

  const streamUrl = fileView.url ?? "";

  const isImageFile =
    statement?.contentType?.startsWith("image/") ||
    /\.(png|jpg|jpeg|webp|bmp)$/i.test(statement?.fileName || "");

  const filteredItems = sortStatementItems(items).filter((item) => {
    if (activeTab !== "ALL" && item.statementType !== activeTab) {
      return false;
    }
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      return (
        (item.label || "").toLowerCase().includes(q) ||
        (item.code || "").toLowerCase().includes(q)
      );
    }
    return true;
  });

  const formatNum = (val?: number | null) => {
    if (val === null || val === undefined) return "—";
    return formatFinancialAmount(val);
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/70 backdrop-blur-xs flex items-center justify-center p-2 sm:p-4 print:hidden">
      <div className="bg-white rounded-2xl border border-slate-200 shadow-2xl w-full max-w-[96vw] h-[92vh] flex flex-col overflow-hidden">
        {/* Top Bar */}
        <div className="px-4 py-3 border-b border-slate-200 bg-slate-50 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="h-9 w-9 rounded-xl bg-[#006c49] text-white flex items-center justify-center shrink-0">
              <FileText className="h-4 w-4" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-bold text-slate-900 truncate">
                  {isMetaLoading
                    ? "Đang tải chứng từ BCTC..."
                    : statement?.fileName || `BCTC_#${statementId}.pdf`}
                </h3>
                <Badge
                  variant="outline"
                  className="text-[10px] bg-emerald-50 text-[#006c49] border-emerald-200 gap-1 shrink-0"
                >
                  <Cloud className="h-3 w-3" />
                  Lưu trữ Supabase
                </Badge>
                {statement?.processingStatus === "DATA_CONFIRMED" && (
                  <Badge variant="safe" className="text-[10px] shrink-0">
                    <CheckCircle2 className="h-3 w-3 mr-1" />
                    ĐÃ CHỐT SỐ LIỆU
                  </Badge>
                )}
              </div>
              <p className="text-[11px] text-slate-500 truncate">
                {statement?.companyName ? `${statement.companyName} • ` : ""}
                Kỳ báo cáo: {statement?.fiscalYear || statement?.currentPeriodLabel || statement?.period || "Hiện hành"} • Chuẩn mực:{" "}
                {statement?.accountingStandard || "TT200/TT133"}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <a
              href={streamUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 h-8 px-3 rounded-lg border border-slate-200 bg-white hover:bg-slate-100 text-xs font-semibold text-slate-700"
            >
              <ExternalLink className="h-3.5 w-3.5 text-[#006c49]" />
              Mở tab mới / Tải tệp gốc
            </a>

            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={closeDrawer}
              className="h-8 px-3 text-xs font-semibold"
            >
              <X className="h-4 w-4 mr-1" />
              Đóng
            </Button>
          </div>
        </div>

        {/* Split-Screen Content: Left = Original Document | Right = Extracted Accounting Table */}
        <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 min-h-0">
          {/* LEFT PANE: Original PDF / Image Viewer */}
          <div className="lg:col-span-7 border-b lg:border-b-0 lg:border-r border-slate-200 bg-slate-800 flex flex-col min-h-[320px] lg:min-h-0">
            {isImageFile && (
              <div className="px-3 py-1.5 bg-slate-900 text-slate-200 text-xs flex items-center justify-between">
                <span>Chế độ xem ảnh scan gốc</span>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setImageZoom((z) => Math.max(50, z - 25))}
                    className="p-1 rounded hover:bg-slate-700"
                  >
                    <ZoomOut className="h-3.5 w-3.5" />
                  </button>
                  <span className="font-mono text-[11px] w-12 text-center">{imageZoom}%</span>
                  <button
                    type="button"
                    onClick={() => setImageZoom((z) => Math.min(250, z + 25))}
                    className="p-1 rounded hover:bg-slate-700"
                  >
                    <ZoomIn className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            )}

            <div className="flex-1 overflow-auto flex items-center justify-center bg-slate-700/90">
              {fileView.isLoading ? (
                <div className="text-slate-200 text-xs">Đang tải tài liệu gốc...</div>
              ) : fileView.error ? (
                <div className="flex flex-col items-center gap-2 text-slate-200 text-xs">
                  <span>{fileView.error}</span>
                  <Button type="button" size="sm" variant="outline" onClick={fileView.reload}>
                    Thử lại
                  </Button>
                </div>
              ) : !streamUrl ? null : isImageFile ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={streamUrl}
                  alt={statement?.fileName || "BCTC Scan"}
                  style={{ width: `${imageZoom}%`, maxWidth: "none" }}
                  className="mx-auto shadow-lg"
                />
              ) : (
                <iframe
                  src={streamUrl}
                  title="Tài liệu Báo cáo Tài chính gốc"
                  className="w-full h-full border-0 bg-white"
                />
              )}
            </div>
          </div>

          {/* RIGHT PANE: Extracted Indicators Cross-Check Table */}
          <div className="lg:col-span-5 flex flex-col min-h-0 bg-white">
            <div className="p-3 border-b border-slate-200 space-y-2.5 bg-slate-50/60">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-700">
                  Bảng Số liệu Đối chiếu ({filteredItems.length} chỉ tiêu)
                </span>
                <span className="text-[11px] text-slate-400">
                  ĐVT: {statement?.unit || "VNĐ"}
                </span>
              </div>

              {/* Statement Type Tabs */}
              <div className="flex flex-wrap gap-1">
                {[
                  { key: "ALL", label: "Tất cả" },
                  { key: "BALANCE_SHEET", label: "Cân đối kế toán" },
                  { key: "INCOME_STATEMENT", label: "KQ Kinh doanh" },
                  { key: "CASH_FLOW", label: "Lưu chuyển tiền tệ" },
                ].map((t) => (
                  <button
                    key={t.key}
                    type="button"
                    onClick={() => setActiveTab(t.key as typeof activeTab)}
                    className={`px-2.5 py-1 rounded-md text-[11px] font-semibold transition-colors ${
                      activeTab === t.key
                        ? "bg-[#006c49] text-white"
                        : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-100"
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
              </div>

              <div className="relative">
                <Search className="h-3.5 w-3.5 text-slate-400 absolute left-2.5 top-2.5" />
                <Input
                  placeholder="Tìm nhanh theo mã số hoặc tên chỉ tiêu..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="pl-8 h-8 text-xs bg-white"
                />
              </div>
            </div>

            <div className="flex-1 overflow-y-auto">
              {isItemsLoading ? (
                <div className="p-4 space-y-2">
                  <Skeleton className="h-10 w-full" />
                  <Skeleton className="h-10 w-full" />
                  <Skeleton className="h-10 w-full" />
                </div>
              ) : filteredItems.length === 0 ? (
                <div className="p-8 text-center text-xs text-slate-400">
                  Không có chỉ tiêu kế toán phù hợp bộ lọc hiện tại.
                </div>
              ) : (
                <table className="w-full text-xs border-collapse">
                  <thead className="bg-slate-100 text-[10px] font-bold uppercase text-slate-600 sticky top-0 z-10 border-b border-slate-200">
                    <tr>
                      <th className="p-2.5 text-left w-14">Mã</th>
                      <th className="p-2.5 text-left">Chỉ tiêu kế toán</th>
                      <th className="p-2.5 text-right w-28">
                        {statement?.previousPeriodLabel || "Đầu kỳ"}
                      </th>
                      <th className="p-2.5 text-right w-28">
                        {statement?.currentPeriodLabel || "Cuối kỳ"}
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredItems.map((it) => {
                      const prevVal = it.previous ?? it.previousValue ?? null;
                      const curVal = it.current ?? it.currentValue ?? null;
                      return (
                        <tr key={it.id} className="hover:bg-emerald-50/30">
                          <td className="p-2.5 font-mono font-bold text-slate-500">
                            {it.code}
                          </td>
                          <td className="p-2.5">
                            <div className="font-medium text-slate-800 leading-snug">
                              {it.label}
                            </div>
                            {it.edited && (
                              <span className="text-[10px] text-amber-700 font-semibold">
                                ● Đã hiệu chỉnh đối soát
                              </span>
                            )}
                          </td>
                          <td className="p-2.5 text-right font-mono text-slate-600">
                            {formatNum(prevVal)}
                          </td>
                          <td className="p-2.5 text-right font-mono font-bold text-slate-900">
                            {formatNum(curVal)}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
