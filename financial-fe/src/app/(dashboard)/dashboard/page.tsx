"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useLoanApplicationStore } from "@/stores/loan-application-store";
import { useStatementStore } from "@/stores/statement-store";
import { dashboardService } from "@/features/dashboard/services";
import { statementService } from "@/features/statements/services";
import { GlobalContextHeader } from "@/features/dashboard/components/global-context-header";
import { CoreKpiScoreboard } from "@/features/dashboard/components/core-kpi-scoreboard";
import { FinancialGrowthChart } from "@/features/dashboard/components/financial-growth-chart";
import { VisualAnalytics } from "@/features/dashboard/components/visual-analytics";
import { FinancialRatioMatrix } from "@/features/dashboard/components/financial-ratio-matrix";
import { AiExecutiveCommentary } from "@/features/dashboard/components/ai-executive-commentary";
import { ActionBar } from "@/features/dashboard/components/action-bar";
import { FinancialStatementOverview } from "@/features/dashboard/components/financial-statement-overview";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Building2,
  UploadCloud,
  FileText,
  Loader2,
  AlertCircle,
  ArrowRight,
  Plus,
} from "lucide-react";
import type { DashboardContext } from "@/features/dashboard/types";

export default function DashboardPage() {
  const router = useRouter();
  const activeLoan = useLoanApplicationStore((state) => state.activeLoanApplication);
  const activeLoanId = useLoanApplicationStore((state) => state.activeLoanApplicationId);

  const statements = useStatementStore((state) => state.statements);
  const activeStatementId = useStatementStore((state) => state.activeStatementId);
  const activeStatement = useStatementStore((state) => state.activeStatement);
  const setActiveStatementId = useStatementStore(
    (state) => state.setActiveStatementId
  );

  const [isMultiYear, setIsMultiYear] = useState(true);

  // Upload state for Zero-statement state
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const { data: overview, isLoading } = useQuery({
    queryKey: ["dashboard-overview", activeLoanId, activeStatementId],
    queryFn: () =>
      dashboardService.getOverview(
        undefined,
        activeStatementId || undefined,
        activeLoanId || undefined
      ),
    enabled: Boolean(activeLoanId),
    staleTime: 30 * 1000,
    refetchInterval: (query) => {
      const aiStatus = query.state.data?.aiCommentary?.aiGenerationStatus;
      return aiStatus === "PROCESSING" || aiStatus === "PENDING" ? 3000 : false;
    },
    retry: 1,
  });

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const file = e.target.files[0];
      if (file.size > 25 * 1024 * 1024) {
        setUploadError("Dung lượng file vượt quá 25MB.");
        return;
      }
      setUploadFile(file);
      setUploadError(null);
    }
  };

  const handleDirectUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile || !activeLoanId) {
      setUploadError("Vui lòng chọn tệp Báo cáo Tài chính dạng PDF hoặc hình ảnh scan.");
      return;
    }

    try {
      setIsUploading(true);
      setUploadError(null);

      const res = await statementService.upload(
        uploadFile,
        "current",
        true,
        false,
        activeLoanId
      );
      router.push(`/statements/${res.id}/analysis?step=2`);
    } catch (err: unknown) {
      const message =
        (err as { message?: string })?.message ||
        "Tải lên tệp BCTC thất bại. Vui lòng kiểm tra định dạng hoặc dung lượng file.";
      setUploadError(message);
    } finally {
      setIsUploading(false);
    }
  };

  // 1. Zero Loan Application State
  if (!activeLoanId) {
    return (
      <div className="max-w-3xl mx-auto py-12">
        <Card className="bg-white border border-slate-200 shadow-xs text-center overflow-hidden">
          <div className="bg-[#006c49] text-white p-6 space-y-2">
            <div className="h-12 w-12 rounded-2xl bg-white/15 flex items-center justify-center mx-auto">
              <Building2 className="h-6 w-6" />
            </div>
            <h1 className="text-xl font-bold tracking-tight">
              Chào mừng đến với Hệ thống Thẩm định Tín dụng Doanh nghiệp
            </h1>
            <p className="text-xs text-emerald-100 max-w-lg mx-auto">
              Hãy khởi tạo Hồ sơ Yêu cầu Vay vốn đầu tiên, chọn Nhóm ngành kinh doanh để hệ thống tự động áp dụng bộ ngưỡng 14 chỉ số tài chính tương ứng.
            </p>
          </div>
          <CardContent className="p-8 space-y-4">
            <Link href="/loan-applications?new=1">
              <Button className="bg-[#006c49] hover:bg-[#00563a] text-white font-bold text-xs h-10 px-6 gap-1.5">
                <Plus className="h-4 w-4" />
                Khởi tạo Hồ sơ Yêu cầu Vay vốn
              </Button>
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  // 2. Loading Skeleton
  if (isLoading) {
    return (
      <div className="space-y-4 max-w-7xl mx-auto">
        <Skeleton className="h-28 w-full rounded-xl bg-slate-200" />
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <Skeleton className="h-28 rounded-xl bg-slate-200" />
          <Skeleton className="h-28 rounded-xl bg-slate-200" />
          <Skeleton className="h-28 rounded-xl bg-slate-200" />
          <Skeleton className="h-28 rounded-xl bg-slate-200" />
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <Skeleton className="lg:col-span-2 h-72 rounded-xl bg-slate-200" />
          <Skeleton className="h-72 rounded-xl bg-slate-200" />
        </div>
        <Skeleton className="h-60 w-full rounded-xl bg-slate-200" />
      </div>
    );
  }

  // 3. Zero Statement State within selected Loan Application
  const hasStatement =
    statements.length > 0 ||
    Boolean(overview?.context?.financialStatementId) ||
    Boolean(activeStatementId);

  if (!hasStatement) {
    return (
      <div className="max-w-4xl mx-auto py-8 space-y-6">
        <Card className="bg-white border border-slate-200 shadow-sm overflow-hidden">
          <div className="bg-[#006c49] text-white p-5 text-center space-y-1.5">
            <h2 className="text-base sm:text-lg font-bold tracking-tight">
              Tải lên Báo cáo Tài chính đầu tiên cho hồ sơ này
            </h2>
          </div>

          <CardContent className="p-8 space-y-6">
            {uploadError && (
              <div className="p-3.5 rounded-lg bg-rose-50 border border-rose-200 flex items-start gap-2.5 text-xs text-rose-700">
                <AlertCircle className="h-4 w-4 shrink-0 text-rose-600 mt-0.5" />
                <div className="flex-1 font-medium">{uploadError}</div>
              </div>
            )}

            <form onSubmit={handleDirectUpload} className="space-y-6">
              <div className="border-2 border-dashed border-slate-300 hover:border-[#006c49] rounded-2xl p-10 text-center transition-colors bg-slate-50/60">
                <input
                  type="file"
                  id="dashboard-dropzone-input"
                  className="hidden"
                  accept=".pdf,.png,.jpg,.jpeg,.tiff,.bmp"
                  onChange={handleFileChange}
                  disabled={isUploading}
                />
                <label
                  htmlFor="dashboard-dropzone-input"
                  className="cursor-pointer flex flex-col items-center justify-center space-y-3"
                >
                  <div className="h-16 w-16 rounded-2xl bg-[#006c49]/10 text-[#006c49] flex items-center justify-center border border-[#006c49]/20 shadow-xs">
                    <UploadCloud className="h-8 w-8" />
                  </div>

                  {uploadFile ? (
                    <div className="space-y-1">
                      <div className="text-sm font-bold text-slate-900 flex items-center justify-center gap-1.5">
                        <FileText className="h-4 w-4 text-[#006c49]" />
                        {uploadFile.name}
                      </div>
                      <p className="text-xs text-slate-500">
                        {(uploadFile.size / (1024 * 1024)).toFixed(2)} MB • Nhấp để đổi file khác
                      </p>
                    </div>
                  ) : (
                    <div className="space-y-1">
                      <p className="text-sm font-semibold text-slate-800">
                        Kéo thả file BCTC vào đây hoặc{" "}
                        <span className="text-[#006c49] underline underline-offset-2">
                          chọn từ máy tính
                        </span>
                      </p>
                      <p className="text-xs text-slate-400">
                        PDF, PNG, JPG, TIFF tối đa 25MB
                      </p>
                    </div>
                  )}
                </label>
              </div>

              <div className="flex items-center justify-end gap-4 pt-2">
                <Button
                  type="submit"
                  disabled={!uploadFile || isUploading}
                  className="bg-[#006c49] hover:bg-[#005237] text-white font-semibold text-xs px-6 py-2.5 h-auto shadow-xs"
                >
                  {isUploading ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin mr-2" />
                      Đang lưu Supabase &amp; gửi OCR...
                    </>
                  ) : (
                    <>
                      Tải lên &amp; Khởi động Phân tích OCR
                      <ArrowRight className="h-4 w-4 ml-2" />
                    </>
                  )}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>
    );
  }

  const contextData: DashboardContext = {
    loanApplicationId: overview?.context?.loanApplicationId || activeLoan?.id,
    loanApplicationCode: overview?.context?.loanApplicationCode || activeLoan?.applicationCode,
    industryGroupId: overview?.context?.industryGroupId || activeLoan?.industryGroupId,
    industryGroupCode: overview?.context?.industryGroupCode || activeLoan?.industryGroupCode,
    industryGroupName: overview?.context?.industryGroupName || activeLoan?.industryGroupName,
    companyName:
      overview?.context?.companyName || activeLoan?.companyName || "Doanh nghiệp",
    taxCode: overview?.context?.taxCode || activeLoan?.taxCode || "Chưa có dữ liệu",
    accountingStandard:
      overview?.context?.accountingStandard ||
      activeStatement?.accountingStandard ||
      "TT 200/2014/TT-BTC",
    selectedPeriod:
      overview?.context?.selectedPeriod ||
      activeStatement?.currentPeriodLabel ||
      (activeStatement?.fiscalYear ? `Năm ${activeStatement.fiscalYear}` : null) ||
      activeStatement?.period ||
      "Hiện hành",
    currencyUnit: overview?.context?.currencyUnit || activeStatement?.unit || "VND",
    hasCompany: true,
    hasFinancialStatement: true,
    dataStatus: overview?.context?.dataStatus || "READY",
    financialStatementId:
      overview?.context?.financialStatementId || activeStatementId || undefined,
    fileName: overview?.context?.fileName || activeStatement?.fileName,
  };

  return (
    <div className="mx-auto max-w-7xl space-y-4 pb-10">
      <div className="grid grid-cols-1 items-stretch gap-4 xl:grid-cols-10">
        <section className="min-w-0 xl:col-span-4" aria-label="Thông tin hồ sơ">
          <GlobalContextHeader context={contextData} />
        </section>

        <div className="min-w-0 xl:col-span-6 xl:min-h-0">
          <FinancialStatementOverview
            statements={statements}
            activeStatementId={activeStatementId}
            isMultiYear={isMultiYear}
            onModeChange={setIsMultiYear}
            onSelectStatement={setActiveStatementId}
          />
        </div>
      </div>

      <CoreKpiScoreboard
        kpis={overview?.coreKpis || []}
        periodLabel={contextData.selectedPeriod}
        capitalStructure={overview?.visualAnalytics?.capitalStructure}
      />

      <div
        className={`grid grid-cols-1 items-stretch gap-4 ${
          isMultiYear ? "lg:grid-cols-2" : ""
        }`}
      >
        {isMultiYear && (
          <FinancialGrowthChart
            loanApplicationId={contextData.loanApplicationId}
          />
        )}
        <VisualAnalytics
          data={overview?.visualAnalytics || { ratioComparisons: [] }}
          companyShortName={activeLoan?.companyName || "Doanh nghiệp"}
        />
      </div>

      <FinancialRatioMatrix
        financialRatios={overview?.financialRatios}
      />

      <AiExecutiveCommentary
        commentary={overview?.aiCommentary}
        statementId={contextData.financialStatementId}
      />

      <ActionBar overview={overview} statementId={contextData.financialStatementId} />
    </div>
  );
}
