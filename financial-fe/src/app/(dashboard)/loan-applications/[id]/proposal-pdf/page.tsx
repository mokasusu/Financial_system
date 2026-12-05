"use client";

import { use, Suspense, useState, type ReactNode } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { loanApplicationService } from "@/features/loan-applications/services";
import { useLoanApplicationStore } from "@/stores/loan-application-store";
import type { StatementLineAnalysis } from "@/features/loan-applications/types";
import { formatFinancialAmount } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Printer,
  ArrowLeft,
  Eye,
  AlertTriangle,
  ShieldAlert,
  Pencil,
  Check,
  RotateCcw,
} from "lucide-react";

interface ProposalPdfPageProps {
  params: Promise<{ id: string }>;
}

function StatementTableBlock({
  title,
  periodColumns,
  items,
  proportionHeader,
  renderCommentary,
}: {
  title: string;
  periodColumns: string[];
  items: StatementLineAnalysis[];
  proportionHeader?: string;
  renderCommentary?: (key: string, value: string) => ReactNode;
}) {
  const fmt = (v?: number | null) =>
    v === null || v === undefined ? "—" : formatFinancialAmount(v);

  if (!items || items.length === 0) {
    return (
      <div className="space-y-1.5">
        <h4 className="text-xs font-bold text-slate-800 uppercase">{title}</h4>
        <div className="p-3 border border-slate-300 rounded text-xs italic text-slate-600">
          Chưa có dữ liệu trong bộ Báo cáo Tài chính đầu vào.
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-1.5">
      <h4 className="text-xs font-bold text-slate-900 uppercase">{title}</h4>
      <table className="w-full text-[11px] border-collapse border border-slate-300">
        <thead className="bg-slate-100 text-slate-800">
          <tr>
            <th className="border border-slate-300 px-2 py-1.5 text-center w-12">Mã</th>
            <th className="border border-slate-300 px-2 py-1.5 text-left">Chỉ tiêu kế toán</th>
            {periodColumns.map((col) => (
              <th key={col} className="border border-slate-300 px-2 py-1.5 text-right w-28">
                {col}
              </th>
            ))}
            {proportionHeader && (
              <th className="border border-slate-300 px-2 py-1.5 text-right w-20">
                {proportionHeader}
              </th>
            )}
            <th className="border border-slate-300 px-2 py-1.5 text-left w-40">
              Biến động qua các kỳ
            </th>
          </tr>
        </thead>
        <tbody>
          {items.map((row, idx) => (
            <tr key={`${row.code}-${idx}`} className="even:bg-slate-50/40">
              <td className="border border-slate-300 px-2 py-1 text-center font-mono text-slate-600">
                {row.code}
              </td>
              <td className="border border-slate-300 px-2 py-1 font-medium text-slate-900">
                {row.label}
              </td>
              {periodColumns.map((col) => (
                <td
                  key={col}
                  className="border border-slate-300 px-2 py-1 text-right font-mono text-slate-800"
                >
                  {fmt(row.periodValues?.[col])}
                </td>
              ))}
              {proportionHeader && (
                <td className="border border-slate-300 px-2 py-1 text-right font-mono text-slate-700">
                  {row.structureProportionPercent !== null &&
                  row.structureProportionPercent !== undefined
                    ? `${Number(row.structureProportionPercent).toFixed(1)}%`
                    : "—"}
                </td>
              )}
              <td className="border border-slate-300 px-2 py-1 text-slate-700">
                {renderCommentary
                  ? renderCommentary(
                      `financial-line:${title}:${row.code}:${idx}`,
                      row.fluctuationText || "Chưa có dữ liệu"
                    )
                  : row.fluctuationText || "Chưa có dữ liệu"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ProposalPdfContent({ params }: ProposalPdfPageProps) {
  const resolvedParams = use(params);
  const loanId = Number(resolvedParams.id);
  const searchParams = useSearchParams();
  const statementIdParam = searchParams.get("statementId");
  const preferredStmtId = statementIdParam ? Number(statementIdParam) : undefined;
  const editScope = `${loanId}:${preferredStmtId ?? "default"}`;

  const openCompareDrawer = useLoanApplicationStore((state) => state.openCompareDrawer);
  const [editingScope, setEditingScope] = useState<string | null>(null);
  const [editedComments, setEditedComments] = useState<Record<string, string>>({});
  const isEditingComments = editingScope === editScope;
  const hasCurrentEdits = Object.keys(editedComments).some((key) =>
    key.startsWith(`${editScope}:`)
  );

  const getCommentText = (key: string, originalText: string) => {
    const scopedKey = `${editScope}:${key}`;
    return Object.prototype.hasOwnProperty.call(editedComments, scopedKey)
      ? editedComments[scopedKey]
      : originalText;
  };

  const updateCommentText = (key: string, value: string) => {
    setEditedComments((current) => ({
      ...current,
      [`${editScope}:${key}`]: value,
    }));
  };

  const renderEditableText = (
    key: string,
    originalText: string,
    rows = 3
  ): ReactNode => {
    const value = getCommentText(key, originalText);
    if (!isEditingComments) return value;

    return (
      <span className="block">
        <textarea
          aria-label="Nội dung nhận xét"
          rows={rows}
          value={value}
          onChange={(event) => updateCommentText(key, event.target.value)}
          className="w-full resize-y rounded border border-slate-300 bg-white px-2 py-1 text-[11px] leading-relaxed text-slate-800 focus:border-[#006c49] focus:outline-none focus:ring-1 focus:ring-[#006c49]/20 print:hidden"
        />
        <span className="hidden whitespace-pre-wrap print:block">{value}</span>
      </span>
    );
  };

  const renderEditableList = (
    key: string,
    originalItems: string[],
    listClassName: string
  ) => {
    const value = getCommentText(key, originalItems.join("\n"));
    const items = value.split(/\r?\n/).filter((item) => item.trim().length > 0);

    return (
      <>
        {isEditingComments && (
          <textarea
            aria-label="Danh sách nhận xét"
            rows={Math.max(3, Math.min(8, items.length))}
            value={value}
            onChange={(event) => updateCommentText(key, event.target.value)}
            className="w-full resize-y rounded border border-slate-300 bg-white px-2 py-1 text-[11px] leading-relaxed text-slate-800 focus:border-[#006c49] focus:outline-none focus:ring-1 focus:ring-[#006c49]/20 print:hidden"
          />
        )}
        <ul className={`${listClassName} ${isEditingComments ? "hidden print:block" : ""}`}>
          {items.map((item, index) => (
            <li key={`${key}-${index}`}>{item}</li>
          ))}
        </ul>
      </>
    );
  };

  const {
    data: report,
    isLoading,
    isError,
    error,
  } = useQuery({
    queryKey: ["credit-proposal-report", loanId, preferredStmtId],
    queryFn: () => loanApplicationService.getCreditProposalReport(loanId, preferredStmtId),
    enabled: Boolean(loanId),
    retry: 1,
  });

  const handlePrintPdf = () => {
    if (typeof window !== "undefined") {
      const prevTitle = document.title;
      if (report) {
        document.title = `To_Trinh_Tin_Dung_${report.applicationCode}_${
          report.generalCompanyInfo.taxCode !== "Chưa có dữ liệu"
            ? report.generalCompanyInfo.taxCode
            : "DN"
        }`;
      }
      window.print();
      setTimeout(() => {
        document.title = prevTitle;
      }, 800);
    }
  };

  const fmtVnd = (v?: number | null) =>
    v === null || v === undefined
      ? "Chưa có dữ liệu"
      : `${formatFinancialAmount(v)} VNĐ`;

  if (isLoading) {
    return (
      <div className="max-w-5xl mx-auto space-y-4 py-6">
        <Skeleton className="h-14 w-full rounded-xl" />
        <Skeleton className="h-[800px] w-full rounded-xl" />
      </div>
    );
  }

  if (isError || !report) {
    const errMsg =
      (error as { message?: string })?.message ||
      "Hồ sơ vay chưa có Báo cáo Tài chính nào được xác nhận số liệu để tổng hợp Tờ trình.";
    return (
      <div className="max-w-2xl mx-auto py-12">
        <div className="bg-white rounded-2xl border border-rose-200 p-6 text-center space-y-4">
          <AlertTriangle className="h-10 w-10 text-rose-600 mx-auto" />
          <h2 className="text-base font-bold text-slate-900">
            Chưa thể kết xuất Tờ trình Cấp tín dụng
          </h2>
          <p className="text-xs text-slate-600 leading-relaxed">{errMsg}</p>
          <div className="flex justify-center gap-2">
            <Link href="/loan-applications">
              <Button variant="outline" size="sm" className="text-xs">
                Quay lại Hồ sơ Vay vốn
              </Button>
            </Link>
            <Link href="/statements/pipeline">
              <Button size="sm" className="bg-[#006c49] text-white text-xs">
                Tải lên &amp; Xác nhận BCTC
              </Button>
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const s1 = report.generalCompanyInfo;
  const s2 = report.creditRequestInfo;
  const s3 = report.financialConditionAnalysis;
  const s4 = report.financialRatioGroups;
  const s5 = report.repaymentCapacityAssessment;
  const s6 = report.financialRiskAssessment;
  const s7 = report.appraisalConclusion;
  const s8 = report.creditProposal;
  const s9 = report.signatureBlock;

  // Flatten key ratios for Vector SVG Benchmark Chart
  const allRatios = s4.flatMap((g) => g.ratios);
  const chartRatios = allRatios
    .filter((r) => r.normalizedValue !== null && r.normalizedValue !== undefined)
    .slice(0, 8);

  const debtPct = Math.max(0, Math.min(100, Number(s3.capitalAndAssetChart?.debtPercent ?? 0)));
  const equityPct = Math.max(0, Math.min(100, Number(s3.capitalAndAssetChart?.equityPercent ?? 0)));
  const curAssetsPct = Math.max(
    0,
    Math.min(100, Number(s3.capitalAndAssetChart?.currentAssetsPercent ?? 0))
  );
  const nonCurAssetsPct = Math.max(0, 100 - curAssetsPct);

  return (
    <div className="space-y-5 pb-12 print:space-y-0 print:pb-0">
      {/* Top Action Toolbar (Hidden when printing/saving PDF) */}
      <div className="max-w-[210mm] mx-auto bg-white border border-slate-200 rounded-xl p-3.5 shadow-xs flex flex-wrap items-center justify-between gap-3 print:hidden">
        <div className="flex items-center gap-2">
          <Link href="/loan-applications">
            <Button variant="outline" size="sm" className="h-9 text-xs gap-1.5">
              <ArrowLeft className="h-3.5 w-3.5" />
              Hồ sơ Vay vốn
            </Button>
          </Link>

          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => openCompareDrawer(report.activeStatementId)}
            className="h-9 text-xs gap-1.5 border-slate-300 text-slate-700"
          >
            <Eye className="h-3.5 w-3.5 text-[#006c49]" />
            Đối chiếu BCTC gốc
          </Button>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <span className="text-[11px] text-slate-500 hidden sm:inline">
            Định dạng chuẩn A4 ngân hàng (01 file PDF duy nhất)
          </span>
          <Button
            type="button"
            variant="outline"
            onClick={() =>
              setEditingScope(isEditingComments ? null : editScope)
            }
            className="h-9 gap-1.5 text-xs"
          >
            {isEditingComments ? (
              <>
                <Check className="h-3.5 w-3.5 text-[#006c49]" />
                Hoàn tất chỉnh sửa
              </>
            ) : (
              <>
                <Pencil className="h-3.5 w-3.5 text-[#006c49]" />
                Chỉnh sửa nhận xét
              </>
            )}
          </Button>
          {hasCurrentEdits && (
            <Button
              type="button"
              variant="outline"
              onClick={() => setEditedComments({})}
              className="h-9 gap-1.5 text-xs text-slate-600"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Khôi phục nội dung gốc
            </Button>
          )}
          <Button
            onClick={handlePrintPdf}
            className="h-9 bg-[#006c49] hover:bg-[#00563a] text-white text-xs font-bold px-5 gap-1.5 shadow-xs"
          >
            <Printer className="h-4 w-4" />
            Xuất File PDF Tờ trình &amp; Báo cáo
          </Button>
        </div>
      </div>
      {isEditingComments && (
        <p className="max-w-[210mm] mx-auto text-[11px] text-slate-600 print:hidden">
          Chỉnh sửa áp dụng cho bản tờ trình đang xuất; không thay đổi nhận xét trong dữ liệu phân tích đã lưu.
        </p>
      )}

      {/* A4 BANKING DOCUMENT SHEET */}
      <article className="max-w-[210mm] mx-auto bg-white border border-slate-200 shadow-md print:shadow-none print:border-0 p-8 sm:p-10 print:p-0 text-slate-900 space-y-6 text-[12px] leading-relaxed">
        {/* DOCUMENT HEADER (CHUẨN THỂ THỨC NGÂN HÀNG) */}
        <header className="border-b-2 border-[#006c49] pb-4 space-y-4">
          <div className="grid grid-cols-2 gap-4 text-center">
            <div className="space-y-0.5">
              <div className="font-bold text-[11px] uppercase tracking-wide text-slate-700">
                KHỐI TÍN DỤNG KHÁCH HÀNG DOANH NGHIỆP
              </div>
              <div className="font-extrabold text-[12px] uppercase text-[#006c49]">
                BỘ PHẬN THẨM ĐỊNH &amp; PHÂN TÍCH TÀI CHÍNH
              </div>
              <div className="text-[11px] font-mono text-slate-600 pt-1">
                Số hồ sơ: <strong>{report.applicationCode}</strong>
              </div>
            </div>

            <div className="space-y-0.5">
              <div className="font-bold text-[11px] uppercase text-slate-800">
                CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
              </div>
              <div className="font-semibold text-[11px] underline underline-offset-4 text-slate-700">
                Độc lập - Tự do - Hạnh phúc
              </div>
              <div className="text-[11px] italic text-slate-600 pt-1">
                {s9.reportDateDisplay}
              </div>
            </div>
          </div>

          <div className="text-center pt-2 space-y-1">
            <h1 className="text-lg font-extrabold uppercase tracking-tight text-[#006c49]">
              BÁO CÁO PHÂN TÍCH TÀI CHÍNH &amp; TỜ TRÌNH ĐỀ XUẤT CẤP TÍN DỤNG
            </h1>
            <p className="text-xs font-semibold text-slate-700">
              Khách hàng: <span className="uppercase">{s1.companyName}</span> • Mã số thuế:{" "}
              <span className="font-mono">{s1.taxCode}</span>
            </p>
          </div>
        </header>

        {/* MỤC 1: THÔNG TIN CHUNG VỀ DOANH NGHIỆP */}
        <section className="space-y-2 break-inside-avoid">
          <h2 className="text-xs font-extrabold uppercase bg-[#006c49] text-white px-3 py-1.5 rounded-xs">
            1. THÔNG TIN CHUNG VỀ DOANH NGHIỆP
          </h2>
          <table className="w-full text-xs border-collapse border border-slate-300">
            <tbody>
              <tr>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5 w-44">
                  Tên doanh nghiệp
                </td>
                <td className="border border-slate-300 px-3 py-1.5 font-bold" colSpan={3}>
                  {s1.companyName}
                </td>
              </tr>
              <tr>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5">
                  Mã số thuế
                </td>
                <td className="border border-slate-300 px-3 py-1.5 font-mono">{s1.taxCode}</td>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5 w-44">
                  Loại hình doanh nghiệp
                </td>
                <td className="border border-slate-300 px-3 py-1.5">{s1.companyTypeDisplay}</td>
              </tr>
              <tr>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5">
                  Nhóm ngành áp dụng ngưỡng
                </td>
                <td className="border border-slate-300 px-3 py-1.5 font-semibold text-[#006c49]">
                  {s1.industryGroupName}
                </td>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5">
                  Người đại diện pháp luật
                </td>
                <td className="border border-slate-300 px-3 py-1.5">{s1.legalRepresentative}</td>
              </tr>
              <tr>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5">
                  Ngành nghề kinh doanh
                </td>
                <td className="border border-slate-300 px-3 py-1.5" colSpan={3}>
                  {s1.businessDetail}
                </td>
              </tr>
              <tr>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5">
                  Địa chỉ trụ sở
                </td>
                <td className="border border-slate-300 px-3 py-1.5">{s1.address}</td>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5">
                  Thông tin liên hệ
                </td>
                <td className="border border-slate-300 px-3 py-1.5">{s1.contactInfo}</td>
              </tr>
              <tr>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5">
                  Kỳ BCTC được phân tích
                </td>
                <td className="border border-slate-300 px-3 py-1.5 font-semibold">
                  {s1.analyzedPeriodsSummary}
                </td>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5">
                  Chuẩn mực &amp; Đơn vị tính
                </td>
                <td className="border border-slate-300 px-3 py-1.5">
                  {s1.accountingStandard} ({s1.currencyUnit})
                </td>
              </tr>
            </tbody>
          </table>
        </section>

        {/* MỤC 2: THÔNG TIN ĐỀ NGHỊ CẤP TÍN DỤNG */}
        <section className="space-y-2 break-inside-avoid">
          <h2 className="text-xs font-extrabold uppercase bg-[#006c49] text-white px-3 py-1.5 rounded-xs">
            2. THÔNG TIN ĐỀ NGHỊ CẤP TÍN DỤNG
          </h2>
          <table className="w-full text-xs border-collapse border border-slate-300">
            <tbody>
              <tr>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5 w-44">
                  Số tiền đề nghị vay
                </td>
                <td className="border border-slate-300 px-3 py-1.5 font-bold font-mono text-[#006c49]">
                  {s2.requestedAmount == null
                    ? s2.requestedAmountDisplay
                    : `${formatFinancialAmount(s2.requestedAmount)} VNĐ`}
                </td>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5 w-44">
                  Thời hạn vay đề nghị
                </td>
                <td className="border border-slate-300 px-3 py-1.5 font-semibold">
                  {s2.loanTermDisplay}
                </td>
              </tr>
              <tr>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5">
                  Mục đích vay vốn
                </td>
                <td className="border border-slate-300 px-3 py-1.5" colSpan={3}>
                  {s2.loanPurpose}
                </td>
              </tr>
              <tr>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5">
                  Phương thức vay
                </td>
                <td className="border border-slate-300 px-3 py-1.5">{s2.borrowingMethod}</td>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5">
                  Phương thức trả nợ
                </td>
                <td className="border border-slate-300 px-3 py-1.5">{s2.repaymentMethod}</td>
              </tr>
              <tr>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5">
                  Tài sản bảo đảm dự kiến
                </td>
                <td className="border border-slate-300 px-3 py-1.5" colSpan={3}>
                  {s2.collateralInfo}
                </td>
              </tr>
            </tbody>
          </table>
        </section>

        {/* MỤC 3: PHÂN TÍCH TÌNH HÌNH TÀI CHÍNH DOANH NGHIỆP */}
        <section className="space-y-4">
          <h2 className="text-xs font-extrabold uppercase bg-[#006c49] text-white px-3 py-1.5 rounded-xs">
            3. PHÂN TÍCH TÌNH HÌNH TÀI CHÍNH DOANH NGHIỆP
          </h2>

          {/* Biểu đồ Cơ cấu Tài sản & Nguồn vốn (Vector SVG sắc nét khi xuất PDF) */}
          {s3.capitalAndAssetChart?.totalAssets && (
            <div className="p-3.5 border border-slate-300 rounded bg-slate-50/50 space-y-2.5 break-inside-avoid">
              <div className="text-[11px] font-bold uppercase text-slate-800">
                 Minh họa Cơ cấu Tài sản &amp; Nguồn vốn kỳ phân tích
              </div>
              <div className="space-y-2">
                <div>
                  <div className="flex justify-between text-[10px] font-semibold mb-1">
                    <span>Tài sản ngắn hạn ({curAssetsPct.toFixed(1)}%)</span>
                    <span>Tài sản dài hạn ({nonCurAssetsPct.toFixed(1)}%)</span>
                  </div>
                  <svg width="100%" height="18" className="rounded overflow-hidden">
                    <rect x="0" y="0" width={`${curAssetsPct}%`} height="18" fill="#006c49" />
                    <rect
                      x={`${curAssetsPct}%`}
                      y="0"
                      width={`${nonCurAssetsPct}%`}
                      height="18"
                      fill="#6ee7b7"
                    />
                  </svg>
                </div>

                <div>
                  <div className="flex justify-between text-[10px] font-semibold mb-1">
                    <span>Nợ phải trả ({debtPct.toFixed(1)}%)</span>
                    <span>Vốn chủ sở hữu ({equityPct.toFixed(1)}%)</span>
                  </div>
                  <svg width="100%" height="18" className="rounded overflow-hidden">
                    <rect x="0" y="0" width={`${debtPct}%`} height="18" fill="#f59e0b" />
                    <rect
                      x={`${debtPct}%`}
                      y="0"
                      width={`${equityPct}%`}
                      height="18"
                      fill="#059669"
                    />
                  </svg>
                </div>
              </div>
            </div>
          )}

          {/* Tóm tắt nhận xét cơ cấu */}
          <div className="p-3 border border-slate-300 rounded space-y-1 text-xs bg-white break-inside-avoid">
            <div className="font-bold text-slate-900">
              Tổng hợp cơ cấu Tài sản, Nguồn vốn, Doanh thu &amp; Lợi nhuận:
            </div>
            <div className="text-slate-800">
              {renderEditableList(
                "section3.observations",
                [
                  ...s3.assetAndCapitalObservations,
                  ...s3.revenueAndProfitObservations,
                  ...s3.cashFlowAndTrendObservations,
                ],
                "list-disc pl-5 space-y-0.5 text-slate-800"
              )}
            </div>
          </div>

          <StatementTableBlock
            title="3.1. Phân tích Bảng Cân đối Kế toán"
            periodColumns={s3.periodColumns}
            items={s3.balanceSheetItems}
            proportionHeader="Tỷ trọng/TTS"
            renderCommentary={renderEditableText}
          />

          <StatementTableBlock
            title="3.2. Phân tích Báo cáo Kết quả Hoạt động Kinh doanh"
            periodColumns={s3.periodColumns}
            items={s3.incomeStatementItems}
            proportionHeader="Tỷ trọng/DTT"
            renderCommentary={renderEditableText}
          />

          <StatementTableBlock
            title="3.3. Phân tích Báo cáo Lưu chuyển Tiền tệ"
            periodColumns={s3.periodColumns}
            items={s3.cashFlowStatementItems}
            renderCommentary={renderEditableText}
          />
        </section>

        {/* MỤC 4: PHÂN TÍCH CÁC CHỈ SỐ TÀI CHÍNH */}
        <section className="space-y-3">
          <h2 className="text-xs font-extrabold uppercase bg-[#006c49] text-white px-3 py-1.5 rounded-xs">
            4. PHÂN TÍCH CÁC CHỈ SỐ TÀI CHÍNH (ĐỐI CHIẾU NGƯỠNG NGÀNH: {s1.industryGroupName})
          </h2>

          {/* Biểu đồ SVG Đối chiếu Thực tế vs Trung bình Ngành */}
          {chartRatios.length > 0 && (
            <div className="p-3.5 border border-slate-300 rounded bg-slate-50/40 space-y-2 break-inside-avoid">
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-bold uppercase text-slate-800">
                  Biểu đồ Đối chiếu Tỷ số Thực tế so với Trung bình Ngành
                </span>
                <div className="flex items-center gap-3 text-[10px]">
                  <span className="inline-flex items-center gap-1">
                    <span className="inline-block w-2.5 h-2.5 bg-[#006c49]" /> Thực tế DN
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <span className="inline-block w-2.5 h-2.5 bg-slate-400" /> Trung bình ngành
                  </span>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-x-6 gap-y-2">
                {chartRatios.map((r) => {
                  const actual = Math.max(0, Number(r.normalizedValue ?? 0));
                  const bench = Math.max(0.01, Number(r.industryBenchmark ?? 1));
                  const maxScale = Math.max(actual, bench) * 1.25;
                  const actualW = Math.min(100, (actual / maxScale) * 100);
                  const benchW = Math.min(100, (bench / maxScale) * 100);
                  const barColor =
                    r.bandStatus === "SAFE"
                      ? "#006c49"
                      : r.bandStatus === "WARNING"
                      ? "#d97706"
                      : "#dc2626";

                  return (
                    <div key={r.ratioCode} className="space-y-0.5">
                      <div className="flex justify-between text-[10px]">
                        <span className="font-semibold text-slate-800 truncate">
                          {r.ratioName}
                        </span>
                        <span className="font-mono font-bold">
                          {r.formattedValue} / Ngành: {bench}
                          {r.unitDisplay === "%" ? "%" : "x"}
                        </span>
                      </div>
                      <svg width="100%" height="12" className="bg-slate-200/70 rounded">
                        <rect x="0" y="0" width={`${actualW}%`} height="6" fill={barColor} />
                        <rect x="0" y="6" width={`${benchW}%`} height="6" fill="#94a3b8" />
                      </svg>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {s4.map((group) => (
            <div key={group.groupCode} className="space-y-1.5">
              <h3 className="text-xs font-bold text-[#006c49] uppercase">{group.groupName}</h3>
              <table className="w-full text-[11px] border-collapse border border-slate-300">
                <thead className="bg-slate-100 text-slate-800">
                  <tr>
                    <th className="border border-slate-300 px-2 py-1.5 text-left w-40">
                      Chỉ số tài chính
                    </th>
                    <th className="border border-slate-300 px-2 py-1.5 text-left w-44">
                      Công thức tính
                    </th>
                    <th className="border border-slate-300 px-2 py-1.5 text-right w-20">
                      Kết quả
                    </th>
                    <th className="border border-slate-300 px-2 py-1.5 text-center w-24">
                      Đánh giá
                    </th>
                    <th className="border border-slate-300 px-2 py-1.5 text-left">
                      Nhận xét đối chiếu ngưỡng ngành
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {group.ratios.map((r) => {
                    const badgeStyle =
                      r.bandStatus === "SAFE"
                        ? "bg-emerald-100 text-emerald-900 font-bold"
                        : r.bandStatus === "WARNING"
                        ? "bg-amber-100 text-amber-900 font-bold"
                        : r.bandStatus === "DANGER"
                        ? "bg-rose-100 text-rose-900 font-bold"
                        : "bg-slate-100 text-slate-600";

                    return (
                      <tr key={r.ratioCode}>
                        <td className="border border-slate-300 px-2 py-1.5 font-semibold text-slate-900">
                          {r.ratioName}
                        </td>
                        <td className="border border-slate-300 px-2 py-1.5 font-mono text-[10px] text-slate-700">
                          {r.formulaDisplay}
                        </td>
                        <td className="border border-slate-300 px-2 py-1.5 text-right font-mono font-bold">
                          {r.formattedValue}
                        </td>
                        <td className={`border border-slate-300 px-2 py-1.5 text-center text-[10px] ${badgeStyle}`}>
                          {r.bandLabel}
                        </td>
                        <td className="border border-slate-300 px-2 py-1.5 text-slate-800">
                          {renderEditableText(
                            `ratio:${group.groupCode}:${r.ratioCode}`,
                            r.commentary,
                            3
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ))}
        </section>

        {/* MỤC 5: ĐÁNH GIÁ KHẢ NĂNG TRẢ NỢ */}
        <section className="space-y-2 break-inside-avoid">
          <h2 className="text-xs font-extrabold uppercase bg-[#006c49] text-white px-3 py-1.5 rounded-xs">
            5. ĐÁNH GIÁ KHẢ NĂNG TRẢ NỢ
          </h2>
          <table className="w-full text-xs border-collapse border border-slate-300">
            <tbody>
              <tr>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5 w-52">
                  Lưu chuyển tiền thuần từ HĐKD
                </td>
                <td className="border border-slate-300 px-3 py-1.5 font-mono font-bold">
                  {s5.operatingCashFlowDisplay}
                </td>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5 w-52">
                  Lợi nhuận sau thuế TNDN
                </td>
                <td className="border border-slate-300 px-3 py-1.5 font-mono font-bold">
                  {s5.netProfitDisplay}
                </td>
              </tr>
              <tr>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5">
                  Tiền &amp; tương đương tiền cuối kỳ
                </td>
                <td className="border border-slate-300 px-3 py-1.5 font-mono">
                  {fmtVnd(s5.cashAndEquivalents)}
                </td>
                <td className="border border-slate-300 bg-slate-50 font-semibold px-3 py-1.5">
                  Tỷ lệ Khoản vay đề nghị / Vốn CSH
                </td>
                <td className="border border-slate-300 px-3 py-1.5 font-mono font-semibold">
                  {s5.requestedLoanToEquityPercent !== null &&
                  s5.requestedLoanToEquityPercent !== undefined
                    ? `${s5.requestedLoanToEquityPercent}%`
                    : "Chưa có dữ liệu"}
                </td>
              </tr>
            </tbody>
          </table>

          <ul className="list-disc pl-5 space-y-1 text-xs text-slate-800 pt-1">
            <li>
              <strong>Khả năng tạo tiền từ hoạt động kinh doanh:</strong>{" "}
              {renderEditableText("repayment.cashFlowGeneration", s5.cashFlowGenerationComment)}
            </li>
            <li>
              <strong>Khả năng thanh toán nghĩa vụ tài chính ngắn hạn:</strong>{" "}
              {renderEditableText("repayment.shortTermObligation", s5.shortTermObligationComment)}
            </li>
            <li>
              <strong>Mức độ đáp ứng nghĩa vụ trả nợ so với đề nghị vay:</strong>{" "}
              {renderEditableText("repayment.debtServiceCoverage", s5.debtServiceCoverageComment)}
            </li>
          </ul>
        </section>

        {/* MỤC 6: ĐÁNH GIÁ RỦI RO TÀI CHÍNH */}
        <section className="space-y-2">
          <h2 className="text-xs font-extrabold uppercase bg-[#006c49] text-white px-3 py-1.5 rounded-xs">
            6. ĐÁNH GIÁ RỦI RO TÀI CHÍNH (MỨC ĐỘ TỔNG THỂ: {s6.overallRiskLevel})
          </h2>
          <div className="text-[11px] text-slate-700">
            Kiểm định cân đối kế toán: Đạt{" "}
            <strong>
              {s6.accountingValidationPassed}/{s6.accountingValidationTotal}
            </strong>{" "}
            quy tắc • Phát hiện <strong>{s6.highOrCriticalCount}</strong> rủi ro mức cao,{" "}
            <strong>{s6.mediumCount}</strong> rủi ro trung bình.
          </div>

          <table className="w-full text-[11px] border-collapse border border-slate-300">
            <thead className="bg-slate-100 text-slate-800">
              <tr>
                <th className="border border-slate-300 px-2 py-1.5 text-left w-36">
                  Khía cạnh rủi ro
                </th>
                <th className="border border-slate-300 px-2 py-1.5 text-left w-44">
                  Nội dung nhận diện
                </th>
                <th className="border border-slate-300 px-2 py-1.5 text-center w-24">Mức độ</th>
                <th className="border border-slate-300 px-2 py-1.5 text-left">
                  Cơ sở đánh giá &amp; Biện pháp kiểm soát
                </th>
              </tr>
            </thead>
            <tbody>
              {s6.riskItems.map((ri, idx) => (
                <tr key={idx}>
                  <td className="border border-slate-300 px-2 py-1.5 font-semibold">
                    {ri.riskAspect}
                  </td>
                  <td className="border border-slate-300 px-2 py-1.5 font-medium">{ri.title}</td>
                  <td
                    className={`border border-slate-300 px-2 py-1.5 text-center font-bold text-[10px] ${
                      ri.severityCode === "HIGH" || ri.severityCode === "CRITICAL"
                        ? "bg-rose-100 text-rose-900"
                        : ri.severityCode === "MEDIUM"
                        ? "bg-amber-100 text-amber-900"
                        : "bg-emerald-100 text-emerald-900"
                    }`}
                  >
                    {ri.severityLabel}
                  </td>
                  <td className="border border-slate-300 px-2 py-1.5 space-y-0.5">
                    <div>
                      • Cơ sở:{" "}
                      {renderEditableText(
                        `risk:${idx}.basis`,
                        ri.basisAndEvidence
                      )}
                    </div>
                    <div className="text-slate-600 italic">
                      • Kiểm soát:{" "}
                      {renderEditableText(
                        `risk:${idx}.control`,
                        ri.controlMeasure
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        {/* MỤC 7: NHẬN XÉT VÀ KẾT LUẬN THẨM ĐỊNH */}
        <section className="space-y-2 break-inside-avoid">
          <h2 className="text-xs font-extrabold uppercase bg-[#006c49] text-white px-3 py-1.5 rounded-xs">
            7. NHẬN XÉT VÀ KẾT LUẬN THẨM ĐỊNH
          </h2>

          <div className="p-3 border border-slate-300 rounded space-y-2 bg-white">
            <div>
              <strong>Đánh giá tổng quát sức khỏe tài chính: </strong>
              {s7.overallHealthScore !== null && s7.overallHealthScore !== undefined ? (
                <span className="font-bold text-[#006c49]">
                  {s7.overallHealthScore}/100 điểm ({s7.healthClassificationDisplay}) —{" "}
                </span>
              ) : null}
              <span>
                {renderEditableText("conclusion.executiveSummary", s7.executiveSummary, 4)}
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
              <div>
                <div className="font-bold text-emerald-900">Điểm mạnh ghi nhận:</div>
                {renderEditableList(
                  "conclusion.strengths",
                  s7.strengths,
                  "list-disc pl-4 space-y-0.5"
                )}
              </div>

              <div>
                <div className="font-bold text-rose-900">
                  Hạn chế &amp; Dấu hiệu cảnh báo cần lưu ý:
                </div>
                {renderEditableList(
                  "conclusion.warningsAndLimitations",
                  [...s7.earlyWarningSignals, ...s7.limitationsAndWeaknesses],
                  "list-disc pl-4 space-y-0.5"
                )}
              </div>
            </div>

            <div>
              <div className="font-bold text-slate-900">
                Các vấn đề trọng tâm cần lưu ý khi xem xét cấp tín dụng:
              </div>
              {renderEditableList(
                "conclusion.creditConsiderations",
                s7.creditConsiderations,
                "list-disc pl-4 space-y-0.5"
              )}
            </div>
          </div>
        </section>

        {/* MỤC 8: ĐỀ XUẤT CẤP TÍN DỤNG */}
        <section className="space-y-2 break-inside-avoid">
          <h2 className="text-xs font-extrabold uppercase bg-[#006c49] text-white px-3 py-1.5 rounded-xs">
            8. ĐỀ XUẤT CẤP TÍN DỤNG (CƠ SỞ THAM KHẢO CHO CHUYÊN VIÊN &amp; CẤP THẨM QUYỀN)
          </h2>

          <div className="p-3 border border-slate-300 rounded space-y-2">
            <div>
              <div className="font-bold text-slate-900">
                8.1. Nhận xét và kiến nghị từ hệ thống phân tích BCTC:
              </div>
              {renderEditableList(
                "proposal.systemRecommendations",
                [...s8.systemRecommendations, ...s8.suggestedControlConditions],
                "list-disc pl-5 space-y-0.5"
              )}
            </div>

            <div>
              <div className="font-bold text-slate-900">
                8.2. Ý kiến thẩm định bổ sung của Chuyên viên lập tờ trình:
              </div>
              <div className="pl-2 pt-0.5 text-slate-800">
                {renderEditableText("proposal.analystCommentary", s8.analystCommentary, 4)}
              </div>
            </div>

            <div className="p-2.5 bg-amber-50 border border-amber-300 rounded text-[11px] text-amber-950 flex items-start gap-2">
              <ShieldAlert className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
              <div>
                <strong>Lưu ý thẩm quyền quyết định:</strong> {s8.decisionSupportDisclaimer}
              </div>
            </div>
          </div>
        </section>

        {/* MỤC 9: PHẦN TRÌNH KÝ VÀ PHÊ DUYỆT */}
        <section className="pt-3 break-inside-avoid">
          <h2 className="text-xs font-extrabold uppercase bg-[#006c49] text-white px-3 py-1.5 rounded-xs mb-3">
            9. PHẦN TRÌNH KÝ VÀ PHÊ DUYỆT
          </h2>

          <div className="grid grid-cols-3 gap-4 border border-slate-300 p-4 text-center">
            <div className="space-y-16 border-r border-slate-200 pr-2">
              <div>
                <div className="font-bold text-xs uppercase text-slate-900">
                  {s9.preparedByTitle}
                </div>
                <div className="text-[10px] italic text-slate-500">
                  (Ký và ghi rõ họ tên)
                </div>
              </div>
              <div className="font-bold text-xs text-slate-900 pt-4">
                {s9.preparedByName || "........................................"}
              </div>
            </div>

            <div className="space-y-16 border-r border-slate-200 px-2">
              <div>
                <div className="font-bold text-xs uppercase text-slate-900">
                  {s9.reviewerTitle}
                </div>
                <div className="text-[10px] italic text-slate-500">
                  (Ý kiến kiểm soát, ký và ghi rõ họ tên)
                </div>
              </div>
              <div className="font-bold text-xs text-slate-400 pt-4">
                ........................................
              </div>
            </div>

            <div className="space-y-16 pl-2">
              <div>
                <div className="font-bold text-xs uppercase text-slate-900">
                  {s9.approverTitle}
                </div>
                <div className="text-[10px] italic text-slate-500">
                  (Ý kiến phê duyệt, ký, đóng dấu)
                </div>
              </div>
              <div className="font-bold text-xs text-slate-400 pt-4">
                ........................................
              </div>
            </div>
          </div>
        </section>
      </article>
    </div>
  );
}

export default function ProposalPdfPage({ params }: ProposalPdfPageProps) {
  return (
    <Suspense
      fallback={
        <div className="max-w-5xl mx-auto py-8 space-y-4">
          <Skeleton className="h-14 w-full rounded-xl" />
          <Skeleton className="h-[720px] w-full rounded-xl" />
        </div>
      }
    >
      <ProposalPdfContent params={params} />
    </Suspense>
  );
}
