"use client";

import { useState, useEffect, Suspense } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { loanApplicationService } from "@/features/loan-applications/services";
import { industryService } from "@/features/industry/services";
import { statementService } from "@/features/statements/services";
import { useLoanApplicationStore } from "@/stores/loan-application-store";
import { useStatementStore } from "@/stores/statement-store";
import { formatFinancialAmount, parseFinancialAmountInput } from "@/lib/utils";
import type {
  LoanApplication,
  LoanApplicationRequest,
  CompanyLegalType,
} from "@/features/loan-applications/types";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Building2,
  Plus,
  Search,
  FileText,
  Upload,
  Eye,
  Edit3,
  Trash2,
  Printer,
  CheckCircle2,
  Clock,
  Sparkles,
  ChevronDown,
  ChevronUp,
  LayoutDashboard,
  X,
  Loader2,
  AlertCircle,
  Info,
  ArrowRight,
} from "lucide-react";

const COMPANY_TYPES: { value: CompanyLegalType; label: string }[] = [
  { value: "JOINT_STOCK_COMPANY", label: "Công ty Cổ phần" },
  { value: "SINGLE_MEMBER_LIMITED_LIABILITY_COMPANY", label: "Công ty TNHH Một thành viên" },
  { value: "MULTI_MEMBER_LIMITED_LIABILITY_COMPANY", label: "Công ty TNHH Hai thành viên trở lên" },
  { value: "PRIVATE_ENTERPRISE", label: "Doanh nghiệp Tư nhân" },
  { value: "PARTNERSHIP_COMPANY", label: "Công ty Hợp danh" },
  { value: "OTHER", label: "Loại hình khác" },
];

function LoanApplicationsContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const queryClient = useQueryClient();

  const activeLoanId = useLoanApplicationStore((state) => state.activeLoanApplicationId);
  const setLoanApplications = useLoanApplicationStore((state) => state.setLoanApplications);
  const setActiveLoanId = useLoanApplicationStore((state) => state.setActiveLoanApplicationId);
  const openCompareDrawer = useLoanApplicationStore((state) => state.openCompareDrawer);
  const setActiveStatementId = useStatementStore((state) => state.setActiveStatementId);

  const [keyword, setKeyword] = useState("");
  const [filterIndustryId, setFilterIndustryId] = useState<string>("");
  const [expandedLoanId, setExpandedLoanId] = useState<number | null>(activeLoanId);

  // Modal Create / Edit state
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingLoan, setEditingLoan] = useState<LoanApplication | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isLookingUpTax, setIsLookingUpTax] = useState(false);
  const [taxHintMessage, setTaxHintMessage] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [isRequestedAmountFocused, setIsRequestedAmountFocused] = useState(false);

  const [formData, setFormData] = useState<LoanApplicationRequest>({
    companyName: "",
    taxCode: "",
    industryGroupId: 0,
    companyType: "JOINT_STOCK_COMPANY",
    businessDetail: "",
    establishedDate: "",
    legalRepresentative: "",
    address: "",
    phone: "",
    email: "",
    website: "",
    loanPurpose: "",
    requestedAmount: undefined,
    loanTermMonths: undefined,
    borrowingMethod: "",
    repaymentMethod: "",
    collateralInfo: "",
    analystNotes: "",
  });

  const { data: industryGroups = [] } = useQuery({
    queryKey: ["industry-groups-active"],
    queryFn: () => industryService.getGroups(true),
  });

  const { data: loansPage, isLoading } = useQuery({
    queryKey: ["loan-applications-list", keyword, filterIndustryId],
    queryFn: () =>
      loanApplicationService.list({
        keyword: keyword || undefined,
        industryGroupId: filterIndustryId ? Number(filterIndustryId) : undefined,
        page: 0,
        size: 50,
      }),
  });

  const loans = loansPage?.items || [];

  const { data: expandedLoanDetail, isLoading: isDetailLoading } = useQuery({
    queryKey: ["loan-application-detail", expandedLoanId],
    queryFn: () => loanApplicationService.getById(expandedLoanId!),
    enabled: Boolean(expandedLoanId),
  });

  useEffect(() => {
    if (loansPage?.items && !keyword && !filterIndustryId) {
      setLoanApplications(loansPage.items);
    }
    if (!expandedLoanId && loans.length > 0) {
      setExpandedLoanId(activeLoanId || loans[0].id);
    }
  }, [loansPage, keyword, filterIndustryId, setLoanApplications, expandedLoanId, loans, activeLoanId]);

  useEffect(() => {
    if (searchParams.get("new") === "1" && industryGroups.length > 0 && !isModalOpen) {
      handleOpenCreate();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams, industryGroups.length]);

  const handleOpenCreate = () => {
    const defaultGroup =
      industryGroups.find((g) => g.groupCode === "MANUFACTURING") || industryGroups[0];
    setEditingLoan(null);
    setFormError(null);
    setTaxHintMessage(null);
    setFormData({
      companyName: "",
      taxCode: "",
      industryGroupId: defaultGroup ? defaultGroup.id : 0,
      companyType: "JOINT_STOCK_COMPANY",
      businessDetail: "",
      establishedDate: "",
      legalRepresentative: "",
      address: "",
      phone: "",
      email: "",
      website: "",
      loanPurpose: "",
      requestedAmount: undefined,
      loanTermMonths: undefined,
      borrowingMethod: "",
      repaymentMethod: "",
      collateralInfo: "",
      analystNotes: "",
    });
    setIsModalOpen(true);
  };

  const handleOpenEdit = (loan: LoanApplication) => {
    setEditingLoan(loan);
    setFormError(null);
    setTaxHintMessage(null);
    setFormData({
      companyName: loan.companyName,
      taxCode: loan.taxCode || "",
      industryGroupId: loan.industryGroupId,
      companyType: loan.companyType || "JOINT_STOCK_COMPANY",
      businessDetail: loan.businessDetail || "",
      establishedDate: loan.establishedDate || "",
      legalRepresentative: loan.legalRepresentative || "",
      address: loan.address || "",
      phone: loan.phone || "",
      email: loan.email || "",
      website: loan.website || "",
      loanPurpose: loan.loanPurpose || "",
      requestedAmount: loan.requestedAmount ?? undefined,
      loanTermMonths: loan.loanTermMonths ?? undefined,
      borrowingMethod: loan.borrowingMethod || "",
      repaymentMethod: loan.repaymentMethod || "",
      collateralInfo: loan.collateralInfo || "",
      analystNotes: loan.analystNotes || "",
    });
    setIsModalOpen(true);
  };

  const handleLookupTaxCode = async () => {
    const code = formData.taxCode?.trim();
    if (!code || editingLoan) return;
    try {
      setIsLookingUpTax(true);
      setTaxHintMessage(null);
      const res = await loanApplicationService.lookupTaxCode(code);
      if (res.found) {
        setFormData((prev) => ({
          ...prev,
          companyName: prev.companyName || res.companyName || "",
          industryGroupId: res.industryGroupId || prev.industryGroupId,
          companyType: res.companyType || prev.companyType,
          businessDetail: prev.businessDetail || res.businessDetail || "",
          establishedDate: prev.establishedDate || res.establishedDate || "",
          legalRepresentative: prev.legalRepresentative || res.legalRepresentative || "",
          address: prev.address || res.address || "",
          phone: prev.phone || res.phone || "",
          email: prev.email || res.email || "",
          website: prev.website || res.website || "",
        }));
        setTaxHintMessage(`Đã tự động điền thông tin doanh nghiệp "${res.companyName}" từ hồ sơ vay trước đó.`);
      } else {
        setTaxHintMessage("Chưa có hồ sơ cũ trùng MST này — vui lòng nhập thông tin doanh nghiệp mới.");
      }
    } catch {
      // Ignore lookup error silently
    } finally {
      setIsLookingUpTax(false);
    }
  };

  const handleSaveLoan = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formData.companyName.trim()) {
      setFormError("Vui lòng nhập Tên doanh nghiệp đề nghị vay vốn.");
      return;
    }
    if (!formData.industryGroupId) {
      setFormError("Vui lòng chọn Nhóm ngành kinh doanh để áp dụng bộ ngưỡng tài chính.");
      return;
    }

    try {
      setIsSubmitting(true);
      setFormError(null);

      const payload: LoanApplicationRequest = {
        ...formData,
        companyName: formData.companyName.trim(),
        taxCode: formData.taxCode?.trim() || undefined,
        businessDetail: formData.businessDetail?.trim() || undefined,
        establishedDate: formData.establishedDate || undefined,
        legalRepresentative: formData.legalRepresentative?.trim() || undefined,
        address: formData.address?.trim() || undefined,
        phone: formData.phone?.trim() || undefined,
        email: formData.email?.trim() || undefined,
        website: formData.website?.trim() || undefined,
        loanPurpose: formData.loanPurpose?.trim() || undefined,
        borrowingMethod: formData.borrowingMethod?.trim() || undefined,
        repaymentMethod: formData.repaymentMethod?.trim() || undefined,
        collateralInfo: formData.collateralInfo?.trim() || undefined,
        analystNotes: formData.analystNotes?.trim() || undefined,
      };

      const saved = editingLoan
        ? await loanApplicationService.update(editingLoan.id, payload)
        : await loanApplicationService.create(payload);

      await queryClient.invalidateQueries({ queryKey: ["loan-applications-list"] });
      await queryClient.invalidateQueries({ queryKey: ["loan-applications-header"] });
      await queryClient.invalidateQueries({ queryKey: ["loan-application-detail", saved.id] });
      await queryClient.invalidateQueries({ queryKey: ["dashboard-overview"] });

      setActiveLoanId(saved.id);
      setExpandedLoanId(saved.id);
      setIsModalOpen(false);

      if (searchParams.get("new") === "1") {
        router.replace("/loan-applications");
      }
    } catch (err: unknown) {
      setFormError(
        (err as { message?: string })?.message || "Lưu hồ sơ yêu cầu vay vốn thất bại."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDeleteLoan = async (loan: LoanApplication) => {
    if (
      !window.confirm(
        `Bạn có chắc chắn muốn xóa hồ sơ vay "${loan.applicationCode} - ${loan.companyName}" không?`
      )
    ) {
      return;
    }
    try {
      await loanApplicationService.remove(loan.id);
      await queryClient.invalidateQueries({ queryKey: ["loan-applications-list"] });
      await queryClient.invalidateQueries({ queryKey: ["loan-applications-header"] });
      if (expandedLoanId === loan.id) {
        setExpandedLoanId(null);
      }
    } catch (err: unknown) {
      alert((err as { message?: string })?.message || "Xóa hồ sơ vay thất bại.");
    }
  };

  const handleDeleteStatement = async (stmtId: number, loanId: number, fileName?: string) => {
    if (!window.confirm(`Xóa tệp BCTC "${fileName || `#${stmtId}`}" khỏi hồ sơ vay này?`)) {
      return;
    }
    try {
      await statementService.deleteStatement(stmtId);
      await queryClient.invalidateQueries({ queryKey: ["loan-application-detail", loanId] });
      await queryClient.invalidateQueries({ queryKey: ["loan-applications-list"] });
      await queryClient.invalidateQueries({ queryKey: ["financial-statements"] });
    } catch (err: unknown) {
      alert((err as { message?: string })?.message || "Xóa tệp BCTC thất bại.");
    }
  };

  const formatVnd = (val?: number | null) => {
    if (val === null || val === undefined) return "Chưa có dữ liệu";
    return formatFinancialAmount(val) + " VNĐ";
  };

  const renderWorkflowBadge = (status: string) => {
    switch (status) {
      case "READY_FOR_PROPOSAL":
        return <Badge variant="safe">SẴN SÀNG XUẤT TỜ TRÌNH</Badge>;
      case "ANALYZING":
        return <Badge variant="warning">ĐANG PHÂN TÍCH BCTC</Badge>;
      default:
        return <Badge variant="outline">KHỞI TẠO HỒ SƠ</Badge>;
    }
  };

  return (
    <div className="max-w-7xl mx-auto space-y-5">

      {/* Search & Filter Bar */}
      <div className="bg-white p-3.5 rounded-xl border border-slate-200 flex flex-col sm:flex-row items-stretch sm:items-center gap-3 shadow-2xs">
        <div className="relative flex-1">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
          <Input
            placeholder="Tìm theo Tên doanh nghiệp, Mã số thuế hoặc Mã hồ sơ (VD: HS-2026...)"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            className="pl-9 h-9 text-xs"
          />
        </div>

        <select
          value={filterIndustryId}
          onChange={(e) => setFilterIndustryId(e.target.value)}
          className="h-9 rounded-lg border border-slate-200 bg-slate-50 px-3 text-xs font-medium text-slate-700 focus:outline-none"
        >
          <option value="">Tất cả nhóm ngành kinh doanh</option>
          {industryGroups.map((g) => (
            <option key={g.id} value={g.id}>
              {g.groupName}
            </option>
          ))}
        </select>

        <Button
          onClick={handleOpenCreate}
          className="bg-[#006c49] hover:bg-[#00563a] text-white text-xs font-bold h-9 px-4 gap-1.5 shadow-xs shrink-0"
        >
          <Plus className="h-4 w-4" />
          Tạo Hồ sơ Vay vốn
        </Button>
      </div>

      {/* Loan Applications List */}
      {isLoading ? (
        <div className="space-y-3">
          <Skeleton className="h-32 w-full rounded-xl" />
          <Skeleton className="h-32 w-full rounded-xl" />
        </div>
      ) : loans.length === 0 ? (
        <Card className="bg-white border-dashed border-2 border-slate-200 py-12 text-center">
          <CardContent className="space-y-4">
            <div className="h-14 w-14 rounded-2xl bg-[#006c49]/10 text-[#006c49] flex items-center justify-center mx-auto">
              <Building2 className="h-7 w-7" />
            </div>
            <div className="space-y-1 max-w-md mx-auto">
              <h3 className="text-base font-bold text-slate-900">
                Chưa có Hồ sơ Yêu cầu Vay vốn nào
              </h3>
              <p className="text-xs text-slate-500">
                Bắt đầu bằng cách tạo hồ sơ yêu cầu vay vốn, chọn nhóm ngành kinh doanh và tải lên các kỳ Báo cáo Tài chính của doanh nghiệp.
              </p>
            </div>
            <Button
              onClick={handleOpenCreate}
              className="bg-[#006c49] hover:bg-[#00563a] text-white text-xs font-bold h-9 px-5"
            >
              <Plus className="h-4 w-4 mr-1.5" />
              Khởi tạo Hồ sơ Vay đầu tiên
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {loans.map((loan) => {
            const isExpanded = expandedLoanId === loan.id;
            const isSelectedActive = activeLoanId === loan.id;
            const statements =
              isExpanded && expandedLoanDetail?.id === loan.id
                ? expandedLoanDetail.statements || []
                : [];

            return (
              <Card
                key={loan.id}
                className={`bg-white transition-all overflow-hidden ${isSelectedActive
                  ? "border-[#006c49] ring-1 ring-[#006c49]/25 shadow-sm"
                  : "border-slate-200"
                  }`}
              >
                <div className="p-4 sm:p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                  <div className="space-y-2 min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-[11px] font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200">
                        {loan.applicationCode}
                      </span>
                      <Badge
                        variant="outline"
                        className="bg-emerald-50 text-[#006c49] border-emerald-200 font-semibold text-[11px]"
                      >
                        Ngành: {loan.industryGroupName}
                      </Badge>
                      {/* {renderWorkflowBadge(loan.workflowStatus)}
                      {isSelectedActive && (
                        <span className="text-[10px] font-bold text-[#006c49] bg-[#006c49]/10 px-2 py-0.5 rounded-full">
                          ● Đang chọn làm việc
                        </span>
                      )} */}
                    </div>

                    <div>
                      <h2 className="text-base sm:text-lg font-bold text-slate-900 truncate">
                        {loan.companyName}
                      </h2>
                      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500 mt-1">
                        <span>
                          MST:{" "}
                          <strong className="font-mono text-sm font-bold text-slate-900">
                            {loan.taxCode || "Chưa có dữ liệu"}
                          </strong>
                        </span>
                        <span>•</span>
                        <span>
                          Số tiền đề nghị vay:{" "}
                          <strong className="text-sm font-extrabold text-[#006c49] tabular-nums">
                            {formatVnd(loan.requestedAmount)}
                          </strong>
                        </span>
                        {loan.loanTermMonths && (
                          <>
                            <span>•</span>
                            <span>
                              Thời hạn:{" "}
                              <strong className="text-sm font-bold text-slate-900">
                                {loan.loanTermMonths} tháng
                              </strong>
                            </span>
                          </>
                        )}
                      </div>
                    </div>

                    {loan.loanPurpose && (
                      <p className="text-xs text-slate-500 line-clamp-1">
                        <span>Mục đích vay:</span>{" "}
                        <strong className="text-sm font-semibold text-slate-900">
                          {loan.loanPurpose}
                        </strong>
                      </p>
                    )}
                  </div>

                  {/* Action Buttons */}
                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        setActiveLoanId(loan.id);
                        router.push("/statements/pipeline");
                      }}
                      className="h-8 text-xs font-semibold border-[#006c49]/40 text-[#006c49] hover:bg-emerald-50 gap-1"
                    >
                      <Upload className="h-3.5 w-3.5" />
                      Tải BCTC
                    </Button>

                    <Button
                      size="sm"
                      variant="outline"
                      disabled={loan.confirmedStatements === 0}
                      onClick={() => {
                        setActiveLoanId(loan.id);
                        router.push(`/loan-applications/${loan.id}/proposal-pdf`);
                      }}
                      className="h-8 text-xs font-semibold bg-[#006c49] hover:bg-[#00563a] text-white border-transparent gap-1 disabled:opacity-50"
                      title={
                        loan.confirmedStatements === 0
                          ? "Cần ít nhất 01 kỳ BCTC đã xác nhận số liệu để xuất Tờ trình PDF"
                          : "Mở và xuất file PDF Báo cáo & Tờ trình cấp tín dụng (9 mục)"
                      }
                    >
                      <Printer className="h-3.5 w-3.5" />
                      Xuất PDF Tờ trình
                    </Button>

                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => handleOpenEdit(loan)}
                      className="h-8 text-xs px-2.5"
                      title="Chỉnh sửa thông tin doanh nghiệp & đề nghị vay"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                    </Button>

                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => handleDeleteLoan(loan)}
                      className="h-8 text-xs px-2.5 text-rose-600 border-rose-200 hover:bg-rose-50"
                      title="Xóa hồ sơ vay vốn"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>

                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        setActiveLoanId(loan.id);
                        setExpandedLoanId(isExpanded ? null : loan.id);
                      }}
                      className="h-8 text-xs font-semibold text-slate-600 gap-1"
                    >
                      <span>BCTC ({loan.totalStatements})</span>
                      {isExpanded ? (
                        <ChevronUp className="h-4 w-4" />
                      ) : (
                        <ChevronDown className="h-4 w-4" />
                      )}
                    </Button>
                  </div>
                </div>

                {/* Expanded Section: Multiple Financial Statements of this Loan Application */}
                {isExpanded && (
                  <div className="border-t border-slate-100 bg-slate-50/70 p-4 space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
                        Danh sách Báo cáo Tài chính thuộc Hồ sơ ({loan.totalStatements} tệp)
                      </span>
                      <Link
                        href="/statements/pipeline"
                        onClick={() => setActiveLoanId(loan.id)}
                        className="text-xs font-semibold text-[#006c49] hover:underline flex items-center gap-1"
                      >
                        <Plus className="h-3.5 w-3.5" />
                        Tải thêm kỳ BCTC mới
                      </Link>
                    </div>

                    {isDetailLoading ? (
                      <Skeleton className="h-16 w-full rounded-lg" />
                    ) : statements.length === 0 ? (
                      <div className="p-5 rounded-xl bg-white border border-slate-200 text-center text-xs text-slate-500">
                        Chưa có tệp Báo cáo Tài chính nào trong hồ sơ này. Bấm{" "}
                        <button
                          onClick={() => {
                            setActiveLoanId(loan.id);
                            router.push("/statements/pipeline");
                          }}
                          className="text-[#006c49] font-bold underline"
                        >
                          Tải BCTC lên Supabase
                        </button>{" "}
                        để bắt đầu bóc tách OCR.
                      </div>
                    ) : (
                      <div className="grid grid-cols-1 gap-2">
                        {statements.map((st) => {
                          const isConfirmed = st.processingStatus === "DATA_CONFIRMED";
                          const nextStep =
                            st.processingStatus === "QUEUED" || st.processingStatus === "PROCESSING"
                              ? 2
                              : st.processingStatus === "REVIEWING_DATA" || st.processingStatus === "COMPLETED"
                                ? 3
                                : 5;

                          return (
                            <div
                              key={st.id}
                              className="p-3 rounded-xl bg-white border border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs"
                            >
                              <div className="flex items-center gap-3 min-w-0">
                                <div className="h-9 w-9 rounded-lg bg-emerald-50 text-[#006c49] flex items-center justify-center shrink-0">
                                  <FileText className="h-4 w-4" />
                                </div>
                                <div className="min-w-0">
                                  <div className="font-bold text-slate-900 truncate">
                                    {st.fileName || `BCTC_#${st.id}.pdf`}
                                  </div>
                                  <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-500 mt-0.5">
                                    <span>
                                      Kỳ:{" "}
                                      <strong className="text-xs font-bold text-slate-900">
                                        {st.fiscalYear || st.currentPeriodLabel || st.period}
                                      </strong>
                                    </span>
                                    <span>•</span>
                                    <span>
                                      Chuẩn:{" "}
                                      <strong className="text-xs font-bold text-slate-900">
                                        {st.accountingStandard || "Tự động OCR"}
                                      </strong>
                                    </span>
                                    <span>•</span>
                                    {isConfirmed ? (
                                      <span className="text-emerald-700 font-semibold inline-flex items-center gap-1">
                                        <CheckCircle2 className="h-3 w-3" /> Đã xác nhận số liệu
                                      </span>
                                    ) : (
                                      <span className="text-amber-700 font-semibold inline-flex items-center gap-1">
                                        <Clock className="h-3 w-3" /> {st.statusDisplayName || st.processingStatus}
                                      </span>
                                    )}
                                  </div>
                                </div>
                              </div>

                              <div className="flex items-center gap-2 shrink-0">
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => openCompareDrawer(st.id)}
                                  className="h-8 text-xs gap-1 border-slate-300 text-slate-700"
                                  title="Mở xem trực quan chứng từ BCTC gốc đối chiếu số liệu"
                                >
                                  <Eye className="h-3.5 w-3.5 text-[#006c49]" />
                                  Đối chiếu bản gốc
                                </Button>

                                {isConfirmed ? (
                                  <Button
                                    size="sm"
                                    onClick={() => {
                                      setActiveLoanId(loan.id);
                                      setActiveStatementId(st.id);
                                      router.push("/dashboard");
                                    }}
                                    className="h-8 text-xs bg-[#006c49] hover:bg-[#00563a] text-white gap-1"
                                  >
                                    <LayoutDashboard className="h-3.5 w-3.5" />
                                    Xem Dashboard
                                  </Button>
                                ) : (
                                  <Button
                                    size="sm"
                                    onClick={() => {
                                      setActiveLoanId(loan.id);
                                      router.push(`/statements/${st.id}/analysis?step=${nextStep}`);
                                    }}
                                    className="h-8 text-xs bg-amber-600 hover:bg-amber-700 text-white gap-1"
                                  >
                                    Tiếp tục thẩm định
                                    <ArrowRight className="h-3.5 w-3.5" />
                                  </Button>
                                )}

                                <Button
                                  size="sm"
                                  variant="ghost"
                                  onClick={() => handleDeleteStatement(st.id, loan.id, st.fileName)}
                                  className="h-8 px-2 text-rose-600 hover:bg-rose-50"
                                  title="Xóa phiên BCTC này"
                                >
                                  <Trash2 className="h-3.5 w-3.5" />
                                </Button>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                )}
              </Card>
            );
          })}
        </div>
      )}

      {/* Modal Create / Edit Loan Application */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-slate-900/60 backdrop-blur-xs">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-2xl w-full max-w-4xl max-h-[92vh] flex flex-col overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-100 bg-slate-50/80 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  {editingLoan
                    ? `Cập nhật Hồ sơ Vay vốn (${editingLoan.applicationCode})`
                    : "Khởi tạo Hồ sơ Yêu cầu Vay vốn Mới"}
                </h3>
                <p className="text-xs text-slate-500">
                  Các thông tin chưa cung cấp sẽ được hệ thống ghi nhận rõ là &ldquo;Chưa có dữ liệu&rdquo; trên Tờ trình PDF.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setIsModalOpen(false)}
                className="h-8 w-8 rounded-lg flex items-center justify-center text-slate-400 hover:bg-slate-200/60"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleSaveLoan} className="flex-1 overflow-y-auto p-5 space-y-6">
              {formError && (
                <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-700 flex items-center gap-2">
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <span>{formError}</span>
                </div>
              )}

              {/* PHẦN 1: THÔNG TIN DOANH NGHIỆP */}
              <div className="space-y-3">
                <div className="text-xs font-bold uppercase tracking-wider text-[#006c49] border-b border-emerald-100 pb-1.5">
                  I. Thông tin chung về Doanh nghiệp đi vay
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-slate-700">
                      Mã số thuế (MST)
                    </label>
                    <div className="flex gap-1.5">
                      <Input
                        placeholder="VD: 0101234567"
                        value={formData.taxCode || ""}
                        onChange={(e) => setFormData({ ...formData, taxCode: e.target.value })}
                        onBlur={handleLookupTaxCode}
                        className="h-9 text-xs font-mono"
                      />
                      {!editingLoan && (
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={isLookingUpTax || !formData.taxCode?.trim()}
                          onClick={handleLookupTaxCode}
                          className="h-9 text-[11px] shrink-0 px-2.5 text-[#006c49] border-emerald-200"
                          title="Tự động điền thông tin từ hồ sơ cũ cùng MST"
                        >
                          {isLookingUpTax ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          ) : (
                            <Sparkles className="h-3.5 w-3.5" />
                          )}
                        </Button>
                      )}
                    </div>
                  </div>

                  <div className="md:col-span-2 space-y-1">
                    <label className="text-xs font-semibold text-slate-700">
                      Tên đầy đủ Doanh nghiệp <span className="text-rose-500">*</span>
                    </label>
                    <Input
                      required
                      placeholder="VD: Công ty Cổ phần Sản xuất & Thương mại Sao Mai"
                      value={formData.companyName}
                      onChange={(e) => setFormData({ ...formData, companyName: e.target.value })}
                      className="h-9 text-xs"
                    />
                  </div>
                </div>

                {taxHintMessage && (
                  <div className="text-[11px] text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg px-3 py-1.5">
                    {taxHintMessage}
                  </div>
                )}

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-slate-700">
                      Nhóm ngành kinh doanh (Áp dụng Ngưỡng ngành){" "}
                      <span className="text-rose-500">*</span>
                    </label>
                    <select
                      required
                      value={formData.industryGroupId || ""}
                      onChange={(e) =>
                        setFormData({ ...formData, industryGroupId: Number(e.target.value) })
                      }
                      className="w-full h-9 rounded-md border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-800"
                    >
                      <option value="" disabled>
                        -- Chọn nhóm ngành kinh doanh --
                      </option>
                      {industryGroups.map((g) => (
                        <option key={g.id} value={g.id}>
                          {g.groupName} ({g.groupCode})
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-slate-700">
                      Loại hình pháp lý
                    </label>
                    <select
                      value={formData.companyType || "JOINT_STOCK_COMPANY"}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          companyType: e.target.value as CompanyLegalType,
                        })
                      }
                      className="w-full h-9 rounded-md border border-slate-200 bg-white px-3 text-xs text-slate-800"
                    >
                      {COMPANY_TYPES.map((ct) => (
                        <option key={ct.value} value={ct.value}>
                          {ct.label}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div className="md:col-span-2 space-y-1">
                    <label className="text-xs font-semibold text-slate-700">
                      Chi tiết lĩnh vực kinh doanh chính
                    </label>
                    <Input
                      placeholder="VD: Sản xuất bao bì nhựa công nghiệp và xuất khẩu"
                      value={formData.businessDetail || ""}
                      onChange={(e) =>
                        setFormData({ ...formData, businessDetail: e.target.value })
                      }
                      className="h-9 text-xs"
                    />
                  </div>

                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-slate-700">
                      Người đại diện pháp luật
                    </label>
                    <Input
                      placeholder="Họ và tên"
                      value={formData.legalRepresentative || ""}
                      onChange={(e) =>
                        setFormData({ ...formData, legalRepresentative: e.target.value })
                      }
                      className="h-9 text-xs"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div className="md:col-span-2 space-y-1">
                    <label className="text-xs font-semibold text-slate-700">Địa chỉ trụ sở</label>
                    <Input
                      placeholder="Số nhà, đường, quận/huyện, tỉnh/thành phố"
                      value={formData.address || ""}
                      onChange={(e) => setFormData({ ...formData, address: e.target.value })}
                      className="h-9 text-xs"
                    />
                  </div>

                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-slate-700">Số điện thoại</label>
                    <Input
                      placeholder="024..."
                      value={formData.phone || ""}
                      onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                      className="h-9 text-xs"
                    />
                  </div>
                </div>
              </div>

              {/* PHẦN 2: THÔNG TIN ĐỀ NGHỊ CẤP TÍN DỤNG */}
              <div className="space-y-3">
                <div className="text-xs font-bold uppercase tracking-wider text-[#006c49] border-b border-emerald-100 pb-1.5">
                  II. Thông tin Đề nghị Cấp tín dụng (Phục vụ lập Tờ trình)
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-slate-700">
                      Số tiền đề nghị vay (VNĐ)
                    </label>
                    <Input
                      type="text"
                      inputMode="numeric"
                      placeholder="VD: 15,000,000,000"
                      value={formatFinancialAmount(formData.requestedAmount)}
                      onFocus={() => setIsRequestedAmountFocused(true)}
                      onBlur={() => setIsRequestedAmountFocused(false)}
                      onChange={(e) => {
                        const parsed = parseFinancialAmountInput(e.target.value, {
                          allowNegative: false,
                        });
                        if (parsed.valid) {
                          setFormData({
                            ...formData,
                            requestedAmount:
                              parsed.value !== null ? Math.round(parsed.value) : undefined,
                          });
                        }
                      }}
                      className="h-9 text-xs font-mono"
                    />
                  </div>

                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-slate-700">
                      Thời hạn vay (tháng)
                    </label>
                    <Input
                      type="number"
                      min="1"
                      placeholder="VD: 12"
                      value={formData.loanTermMonths ?? ""}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          loanTermMonths: e.target.value ? Number(e.target.value) : undefined,
                        })
                      }
                      className="h-9 text-xs font-mono"
                    />
                  </div>

                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-slate-700">Phương thức vay</label>
                    <Input
                      placeholder="VD: Cho vay theo hạn mức tín dụng"
                      value={formData.borrowingMethod || ""}
                      onChange={(e) =>
                        setFormData({ ...formData, borrowingMethod: e.target.value })
                      }
                      className="h-9 text-xs"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-slate-700">
                      Mục đích vay vốn
                    </label>
                    <textarea
                      rows={2}
                      placeholder="VD: Bổ sung vốn lưu động mua nguyên vật liệu phục vụ sản xuất..."
                      value={formData.loanPurpose || ""}
                      onChange={(e) => setFormData({ ...formData, loanPurpose: e.target.value })}
                      className="w-full rounded-md border border-slate-200 p-2 text-xs focus:outline-none focus:ring-1 focus:ring-[#006c49]"
                    />
                  </div>

                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-slate-700">
                      Phương thức trả nợ gốc &amp; lãi
                    </label>
                    <textarea
                      rows={2}
                      placeholder="VD: Lãi trả hàng tháng, gốc trả cuối kỳ theo từng khế ước nhận nợ..."
                      value={formData.repaymentMethod || ""}
                      onChange={(e) =>
                        setFormData({ ...formData, repaymentMethod: e.target.value })
                      }
                      className="w-full rounded-md border border-slate-200 p-2 text-xs focus:outline-none focus:ring-1 focus:ring-[#006c49]"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-slate-700">
                      Tài sản bảo đảm (nếu có)
                    </label>
                    <textarea
                      rows={2}
                      placeholder="Mô tả tài sản thế chấp / bảo lãnh..."
                      value={formData.collateralInfo || ""}
                      onChange={(e) =>
                        setFormData({ ...formData, collateralInfo: e.target.value })
                      }
                      className="w-full rounded-md border border-slate-200 p-2 text-xs focus:outline-none focus:ring-1 focus:ring-[#006c49]"
                    />
                  </div>

                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-slate-700">
                      Nhận xét / Kiến nghị của Chuyên viên Thẩm định (Mục VIII Tờ trình)
                    </label>
                    <textarea
                      rows={2}
                      placeholder="Ý kiến đề xuất điều kiện tín dụng bổ sung của chuyên viên..."
                      value={formData.analystNotes || ""}
                      onChange={(e) => setFormData({ ...formData, analystNotes: e.target.value })}
                      className="w-full rounded-md border border-slate-200 p-2 text-xs focus:outline-none focus:ring-1 focus:ring-[#006c49]"
                    />
                  </div>
                </div>
              </div>

              <div className="pt-3 border-t border-slate-100 flex items-center justify-end gap-2">
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setIsModalOpen(false)}
                  disabled={isSubmitting}
                  className="h-9 text-xs"
                >
                  Hủy bỏ
                </Button>
                <Button
                  type="submit"
                  disabled={isSubmitting}
                  className="h-9 text-xs font-bold bg-[#006c49] hover:bg-[#00563a] text-white px-5"
                >
                  {isSubmitting ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 mr-1.5 animate-spin" />
                      Đang lưu...
                    </>
                  ) : editingLoan ? (
                    "Lưu cập nhật hồ sơ"
                  ) : (
                    "Khởi tạo Hồ sơ Vay vốn"
                  )}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default function LoanApplicationsPage() {
  return (
    <Suspense
      fallback={
        <div className="max-w-7xl mx-auto space-y-4">
          <Skeleton className="h-24 w-full rounded-xl" />
          <Skeleton className="h-48 w-full rounded-xl" />
        </div>
      }
    >
      <LoanApplicationsContent />
    </Suspense>
  );
}
