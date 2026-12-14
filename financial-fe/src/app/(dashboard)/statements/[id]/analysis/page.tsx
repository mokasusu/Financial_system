"use client";

import { use, useCallback, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useStatementStore } from "@/stores/statement-store";
import {
  statementService,
  pipelineService,
} from "@/features/statements/services";
import { dashboardService } from "@/features/dashboard/services";
import type { DashboardKPI } from "@/features/dashboard/types";
import { MANUAL_ENTRY_CONTENT_TYPE } from "@/features/auth/roles";
import { useStatementFileUrl } from "@/features/statements/use-statement-file-url";
import { formatFinancialAmount, parseFinancialAmountInput } from "@/lib/utils";
import { PipelineStepper } from "@/features/statements/components/pipeline-stepper";
import { sortStatementItems } from "@/features/statements/sort-items";
import type { StatementItem } from "@/features/statements/types";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Cpu,
  Sparkles,
  CheckCircle2,
  Clock,
  ArrowRight,
  ArrowLeft,
  Loader2,
  AlertCircle,
  FileText,
  RotateCw,
  Search,
  X,
  ExternalLink,
  Trash2,
  AlertTriangle,
  Edit3,
  Check,
  RotateCcw,
  Calendar,
} from "lucide-react";

interface AnalysisPageProps {
  params: Promise<{ id: string }>;
}

type EditableStatementItem = Omit<
  StatementItem,
  "currentValue" | "previousValue"
> & {
  currentValue?: number | string;
  previousValue?: number | string;
};

interface StatementItemDraft {
  currentValue?: number | string;
  previousValue?: number | string;
  isDraftModified?: boolean;
}

type ReportPeriodType = "ANNUAL" | "QUARTERLY";

const ROMAN_QUARTER_MAP: Record<string, number> = {
  I: 1,
  II: 2,
  III: 3,
  IV: 4,
};

interface ParsedVietnameseDate {
  day: number;
  month: number;
  year: number;
  display: string;
  iso: string;
}

const parseVietnameseDate = (text?: string | null): ParsedVietnameseDate | null => {
  if (!text) return null;
  const trimmed = text.trim();

  // Match DD/MM/YYYY or D/M/YYYY (or with '-')
  const vnMatch = trimmed.match(/\b(\d{1,2})[/.-](\d{1,2})[/.-]((?:19|20)\d{2})\b/);
  let day: number;
  let month: number;
  let year: number;

  if (vnMatch) {
    day = Number.parseInt(vnMatch[1], 10);
    month = Number.parseInt(vnMatch[2], 10);
    year = Number.parseInt(vnMatch[3], 10);
  } else {
    // Match ISO YYYY-MM-DD
    const isoMatch = trimmed.match(/\b((?:19|20)\d{2})-(\d{1,2})-(\d{1,2})\b/);
    if (!isoMatch) return null;
    year = Number.parseInt(isoMatch[1], 10);
    month = Number.parseInt(isoMatch[2], 10);
    day = Number.parseInt(isoMatch[3], 10);
  }

  if (year < 1990 || year > 2100 || month < 1 || month > 12 || day < 1 || day > 31) {
    return null;
  }
  const check = new Date(Date.UTC(year, month - 1, day));
  if (
    check.getUTCFullYear() !== year ||
    check.getUTCMonth() !== month - 1 ||
    check.getUTCDate() !== day
  ) {
    return null;
  }

  const dd = String(day).padStart(2, "0");
  const mm = String(month).padStart(2, "0");
  return {
    day,
    month,
    year,
    display: `${dd}/${mm}/${year}`,
    iso: `${year}-${mm}-${dd}`,
  };
};

const getQuarterEndDateDisplay = (quarter: number, year: number): string => {
  switch (quarter) {
    case 1:
      return `31/03/${year}`;
    case 2:
      return `30/06/${year}`;
    case 3:
      return `30/09/${year}`;
    default:
      return `31/12/${year}`;
  }
};

const extractQuarterAndYear = (
  text?: string | null
): { quarter?: number; year?: number } => {
  if (!text) return {};
  const trimmed = text.trim();
  const qMatch =
    trimmed.match(
      /(?:Q|QUÝ|QUY)\s*(IV|III|II|I|[1-4])(?:\s*[/-]|\s+NĂM\s+|\s+)?((?:19|20)\d{2})?/i
    ) ||
    trimmed.match(
      /((?:19|20)\d{2})\s*[/-]?\s*(?:Q|QUÝ|QUY)\s*(IV|III|II|I|[1-4])/i
    );
  if (qMatch) {
    const firstIsYear = /^(?:19|20)\d{2}$/.test(qMatch[1]);
    const qToken = (firstIsYear ? qMatch[2] : qMatch[1]).toUpperCase();
    const yToken = firstIsYear ? qMatch[1] : qMatch[2];
    const quarter = ROMAN_QUARTER_MAP[qToken] ?? Number.parseInt(qToken, 10);
    const year = yToken ? Number.parseInt(yToken, 10) : undefined;
    return {
      quarter: quarter >= 1 && quarter <= 4 ? quarter : undefined,
      year,
    };
  }
  const yearMatch = trimmed.match(/\b((?:19|20)\d{2})\b/);
  return {
    year: yearMatch ? Number.parseInt(yearMatch[1], 10) : undefined,
  };
};

const CORE_KPI_DISPLAY = [
  { code: "CURRENT_RATIO", name: "Thanh toán hiện hành" },
  { code: "DEBT_TO_EQUITY", name: "Nợ / Vốn CSH" },
  { code: "ROA", name: "ROA (Sinh lời tài sản)" },
  { code: "ROE", name: "ROE (Sinh lời vốn CSH)" },
] as const;

const KPI_STATUS_STYLES: Record<string, string> = {
  SAFE: "border-emerald-200 bg-emerald-50 text-emerald-800",
  WARNING: "border-amber-200 bg-amber-50 text-amber-800",
  DANGER: "border-rose-200 bg-rose-50 text-rose-800",
  INSUFFICIENT_DATA: "border-slate-200 bg-slate-50 text-slate-500",
};

const normalizePipelineStep = (step: number) => {
  if (step <= 2) return 2;
  if (step === 3) return 3;
  return 4;
};

const formatKpiValue = (kpi: DashboardKPI | undefined) => {
  if (kpi?.value === null || kpi?.value === undefined) return "—";

  const value = Number(kpi.value);
  const formatted = (number: number) =>
    new Intl.NumberFormat("vi-VN", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(number);

  if (kpi.unit === "PERCENT" || kpi.unit === "%") {
    const percentValue = value > 1 || value < -1 ? value : value * 100;
    return `${formatted(percentValue)}%`;
  }
  if (kpi.unit === "DAYS") return `${formatted(value)} ngày`;
  return `${formatted(value)}x`;
};

const formatKpiThreshold = (value: number | null | undefined, unit: string) => {
  if (value === null || value === undefined) return null;
  const formatted = new Intl.NumberFormat("vi-VN", {
    maximumFractionDigits: 2,
  }).format(value);
  return `${formatted}${unit === "PERCENT" || unit === "%" ? "%" : unit === "DAYS" ? " ngày" : "x"}`;
};

const formatEditableValue = (value: number | string | null | undefined) => {
  if (typeof value === "string") {
    if (value === "" || value === "-") return value;
    const parsed = parseFinancialAmountInput(value);
    return parsed.valid && parsed.value !== null ? parsed.formatted : value;
  }
  return formatFinancialAmount(value);
};

export default function StatementAnalysisPipelinePage({ params }: AnalysisPageProps) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const searchParams = useSearchParams();
  const resolvedParams = use(params);
  const statementId = parseInt(resolvedParams.id, 10);

  const stepFromQuery = Number.parseInt(searchParams.get("step") || "2", 10);
  const currentStep = normalizePipelineStep(stepFromQuery || 2);

  // Synchronize URL query param with step
  const goToStep = useCallback((step: number) => {
    const normalizedStep = normalizePipelineStep(step);
    router.push(`/statements/${statementId}/analysis?step=${normalizedStep}`);
  }, [router, statementId]);

  // 1. Query Statement Metadata
  const { data: statement, refetch: refetchStatementMeta } = useQuery({
    queryKey: ["statement-meta", statementId],
    queryFn: () => statementService.getStatementById(statementId),
    enabled: Boolean(statementId),
  });
  const isStatementConfirmed =
    statement?.processingStatus === "DATA_CONFIRMED" ||
    statement?.status === "DATA_CONFIRMED";

  const isManualEntry = statement?.contentType === MANUAL_ENTRY_CONTENT_TYPE;
  const fileView = useStatementFileUrl(isManualEntry || !statement ? null : statementId);
  const filePreviewUrl = fileView.url;

  // User-confirmed reporting period state in Step 3 (supports DD/MM/YYYY e.g. 31/03/2026 & 01/01/2026)
  const [reportPeriodType, setReportPeriodType] = useState<ReportPeriodType>("ANNUAL");
  const [reportQuarter, setReportQuarter] = useState<number>(1);
  const [currentPeriodDate, setCurrentPeriodDate] = useState<string>("");
  const [previousPeriodDate, setPreviousPeriodDate] = useState<string>("");
  const [userEditedPeriod, setUserEditedPeriod] = useState(false);

  // Refetch statement metadata whenever entering Step 3 so OCR-extracted dates are always fresh
  useEffect(() => {
    if (currentStep === 3 && statementId) {
      void refetchStatementMeta();
    }
  }, [currentStep, statementId, refetchStatementMeta]);

  useEffect(() => {
    if (!statement || userEditedPeriod) return;
    const status = statement.processingStatus || statement.status;
    // Do not lock default fallback year while OCR is still running
    if (status === "QUEUED" || status === "PROCESSING" || status === "OCR_PROCESSING") {
      return;
    }

    const curDateParsed =
      parseVietnameseDate(statement.currentPeriodLabel) ??
      parseVietnameseDate(statement.asOfDate);
    const prevDateParsed = parseVietnameseDate(statement.previousPeriodLabel);
    const curQuarterInfo = extractQuarterAndYear(
      statement.period || statement.currentPeriodLabel
    );

    const detectedQuarter =
      curQuarterInfo.quarter ??
      (curDateParsed && curDateParsed.month !== 12
        ? Math.ceil(curDateParsed.month / 3)
        : undefined);
    const isQuarterly = detectedQuarter !== undefined;

    const fallbackYear =
      curDateParsed?.year ??
      statement.fiscalYear ??
      curQuarterInfo.year ??
      new Date().getFullYear();

    const initQuarter = detectedQuarter ?? 1;
    const initCurrentDate =
      curDateParsed?.display ??
      (isQuarterly
        ? getQuarterEndDateDisplay(initQuarter, fallbackYear)
        : `31/12/${fallbackYear}`);
    const initPreviousDate = prevDateParsed?.display ?? `01/01/${fallbackYear}`;

    setReportPeriodType(isQuarterly ? "QUARTERLY" : "ANNUAL");
    setReportQuarter(initQuarter);
    setCurrentPeriodDate(initCurrentDate);
    setPreviousPeriodDate(initPreviousDate);
  }, [statement, userEditedPeriod]);

  const parsedCurrentDate = useMemo(
    () => parseVietnameseDate(currentPeriodDate),
    [currentPeriodDate]
  );
  const parsedPreviousDate = useMemo(
    () => parseVietnameseDate(previousPeriodDate),
    [previousPeriodDate]
  );

  const currentPeriodText =
    parsedCurrentDate?.display ||
    currentPeriodDate.trim() ||
    statement?.currentPeriodLabel ||
    (statement?.asOfDate
      ? new Date(statement.asOfDate).toLocaleDateString("vi-VN")
      : "Kỳ hiện tại");

  const previousPeriodText =
    parsedPreviousDate?.display ||
    previousPeriodDate.trim() ||
    statement?.previousPeriodLabel ||
    (statement?.fiscalYear ? `01/01/${statement.fiscalYear}` : "Kỳ trước");

  // 2. Query Statement Items for Step 3
  const {
    data: items = [],
    isLoading: isItemsLoading,
  } = useQuery({
    queryKey: ["statement-items", statementId],
    queryFn: () => statementService.getItems(statementId),
    enabled: Boolean(statementId) && currentStep === 3,
  });

  // Local state for editing draft items in Step 3
  const [itemDrafts, setItemDrafts] = useState<Record<number, StatementItemDraft>>({});
  const editableItems: EditableStatementItem[] = useMemo(
    () =>
      sortStatementItems(items).map((item) => ({
        ...item,
        currentValue:
          itemDrafts[item.id]?.currentValue ??
          item.currentValue ??
          item.current ??
          0,
        previousValue:
          itemDrafts[item.id]?.previousValue ??
          item.previousValue ??
          item.previous ??
          0,
        isDraftModified:
          itemDrafts[item.id]?.isDraftModified ?? item.isDraftModified ?? false,
      })),
    [items, itemDrafts]
  );
  const [focusedValueField, setFocusedValueField] = useState<string | null>(null);
  const [itemInputErrors, setItemInputErrors] = useState<Record<string, string>>({});
  const [isConfirming, setIsConfirming] = useState(false);
  const [stepError, setStepError] = useState<string | null>(null);
  const [filterCategory, setFilterCategory] = useState<
    "ALL" | "BALANCE_SHEET" | "INCOME_STATEMENT" | "CASH_FLOW_STATEMENT" | "NEEDS_REVIEW"
  >("ALL");
  const [itemSearchQuery, setItemSearchQuery] = useState("");

  // Step 2: Query Real Status with Polling (every 2.5s)
  const [isRetryingOcr, setIsRetryingOcr] = useState(false);
  const { data: statusData, refetch: refetchStatus } = useQuery({
    queryKey: ["statement-status", statementId],
    queryFn: () => statementService.getStatus(statementId),
    enabled: Boolean(statementId) && currentStep === 2,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      if (
        status === "REVIEWING_DATA" ||
        status === "COMPLETED" ||
        status === "FAILED" ||
        status === "DATA_CONFIRMED"
      ) {
        return false;
      }
      return 2500;
    },
  });

  // Automatically transition to Step 3 when OCR completes
  useEffect(() => {
    if (currentStep === 2 && statusData?.status) {
      if (
        statusData.status === "REVIEWING_DATA" ||
        statusData.status === "COMPLETED"
      ) {
        const timer = setTimeout(() => {
          void queryClient.invalidateQueries({ queryKey: ["statement-meta", statementId] });
          void queryClient.invalidateQueries({ queryKey: ["statement-items", statementId] });
          goToStep(3);
        }, 600);
        return () => clearTimeout(timer);
      }
    }
  }, [currentStep, goToStep, queryClient, statementId, statusData?.status]);

  const handleRetryExtract = async () => {
    try {
      setIsRetryingOcr(true);
      setStepError(null);
      await statementService.extract(statementId);
      refetchStatus();
    } catch (err: unknown) {
      const msg =
        (err as { message?: string })?.message ||
        "Kích hoạt bóc tách OCR thất bại. Vui lòng kiểm tra lại dịch vụ OCR.";
      setStepError(msg);
    } finally {
      setIsRetryingOcr(false);
    }
  };

  // Step 4: Query KPI and AI commentary data.
  const {
    data: analysisOverview,
    refetch: refetchOverview,
    isLoading: isOverviewLoading,
    isError: isOverviewError,
    error: overviewError,
  } = useQuery({
    queryKey: ["analysis-overview", statementId],
    queryFn: () => dashboardService.getOverview(undefined, statementId),
    enabled: Boolean(statementId) && currentStep === 4,
    refetchInterval: (query) => {
      const aiStatus = query.state.data?.aiCommentary?.aiGenerationStatus;
      const calculationStatus = query.state.data?.dataStatuses?.calculationStatus;
      return aiStatus === "PROCESSING" ||
        aiStatus === "PENDING" ||
        calculationStatus === "PROCESSING" ||
        calculationStatus === "PENDING"
        ? 3000
        : false;
    },
    retry: 1,
  });

  // Handle cell edit by item ID with live thousand-separator formatting & validation
  const handleItemValueChange = (
    id: number,
    field: "currentValue" | "previousValue",
    val: string
  ) => {
    const cellKey = `${id}:${field}`;
    const parsed = parseFinancialAmountInput(val, { allowNegative: true });

    setItemInputErrors((prev) => {
      if (parsed.valid) {
        if (!(cellKey in prev)) return prev;
        const next = { ...prev };
        delete next[cellKey];
        return next;
      }
      return { ...prev, [cellKey]: parsed.error || "Số tiền không hợp lệ" };
    });

    const nextValue: number | string = parsed.valid
      ? parsed.isIntermediate
        ? parsed.formatted
        : parsed.value !== null
          ? parsed.value
          : ""
      : val;

    setItemDrafts((previous) => ({
      ...previous,
      [id]: {
        ...previous[id],
        [field]: nextValue,
        isDraftModified: true,
      },
    }));
  };

  const handleItemValueBlur = (
    id: number,
    field: "currentValue" | "previousValue",
    currentRaw: number | string | null | undefined
  ) => {
    setFocusedValueField(null);
    if (typeof currentRaw !== "string") return;
    const parsed = parseFinancialAmountInput(currentRaw, { allowNegative: true });
    const cellKey = `${id}:${field}`;
    if (parsed.valid && !parsed.isIntermediate) {
      setItemInputErrors((prev) => {
        if (!(cellKey in prev)) return prev;
        const next = { ...prev };
        delete next[cellKey];
        return next;
      });
      setItemDrafts((previous) => ({
        ...previous,
        [id]: {
          ...previous[id],
          [field]: parsed.value !== null ? parsed.value : "",
          isDraftModified: true,
        },
      }));
    } else if (currentRaw.trim() === "-") {
      setItemInputErrors((prev) => ({
        ...prev,
        [cellKey]: "Vui lòng nhập đầy đủ số tiền",
      }));
    }
  };

  const bsCount = editableItems.filter((i) => i.statementType === "BALANCE_SHEET").length;
  const isCount = editableItems.filter((i) => i.statementType === "INCOME_STATEMENT").length;
  const cfCount = editableItems.filter(
    (i) => i.statementType === "CASH_FLOW" || i.statementType === "CASH_FLOW_STATEMENT"
  ).length;
  const reviewCount = editableItems.filter((i) => i.mappingStatus !== "MATCHED").length;
  const matchedCount = editableItems.filter((i) => i.mappingStatus === "MATCHED").length;

  const filteredItems = editableItems.filter((item) => {
    if (filterCategory === "NEEDS_REVIEW") {
      if (item.mappingStatus === "MATCHED") return false;
    } else if (filterCategory === "CASH_FLOW_STATEMENT") {
      if (item.statementType !== "CASH_FLOW" && item.statementType !== "CASH_FLOW_STATEMENT") return false;
    } else if (filterCategory !== "ALL") {
      if (item.statementType !== filterCategory) return false;
    }

    if (itemSearchQuery.trim()) {
      const q = itemSearchQuery.toLowerCase().trim();
      const matchCode = item.code?.toLowerCase().includes(q);
      const matchLabel = item.label?.toLowerCase().includes(q);
      const matchRawLabel = item.rawLabel?.toLowerCase().includes(q);
      const matchKey = item.key?.toLowerCase().includes(q);
      if (!matchCode && !matchLabel && !matchRawLabel && !matchKey) {
        return false;
      }
    }
    return true;
  });

  // Step 3: Confirm statement data
  const handleConfirmStatement = async () => {
    if (isStatementConfirmed) {
      goToStep(4);
      return;
    }

    if (Object.keys(itemInputErrors).length > 0) {
      setStepError(
        "Có ô số tiền chưa đúng định dạng (chỉ nhập số, dấu âm và dấu phân cách . hoặc ,). Vui lòng kiểm tra các ô viền đỏ."
      );
      return;
    }

    const curDate = parseVietnameseDate(currentPeriodDate);
    const prevDate = parseVietnameseDate(previousPeriodDate);
    if (!curDate) {
      setStepError(
        "Vui lòng nhập ngày Kỳ hiện tại đúng định dạng DD/MM/YYYY (VD: 31/03/2026)."
      );
      return;
    }
    if (!prevDate) {
      setStepError(
        "Vui lòng nhập ngày Kỳ trước đúng định dạng DD/MM/YYYY (VD: 01/01/2026)."
      );
      return;
    }

    const confirmedPeriodName =
      reportPeriodType === "QUARTERLY"
        ? `Quý ${reportQuarter}/${curDate.year}`
        : `Năm ${curDate.year}`;

    try {
      setIsConfirming(true);
      setStepError(null);

      // Save any modified draft items
      const modified = editableItems
        .filter((i) => i.isDraftModified)
        .map((i) => {
          const curParsed =
            typeof i.currentValue === "string"
              ? parseFinancialAmountInput(i.currentValue, { allowNegative: true }).value
              : (i.currentValue ?? 0);
          const prevParsed =
            typeof i.previousValue === "string"
              ? parseFinancialAmountInput(i.previousValue, { allowNegative: true }).value
              : (i.previousValue ?? 0);
          return {
            ...i,
            currentValue: curParsed ?? 0,
            previousValue: prevParsed ?? 0,
          };
        });
      if (modified.length > 0) {
        await statementService.updateItems(statementId, modified);
      }

      // Call backend confirm endpoint with user-confirmed reporting period (locks state to DATA_CONFIRMED)
      const confirmedStatement = await statementService.confirm(statementId, {
        fiscalYear: curDate.year,
        period: confirmedPeriodName,
        asOfDate: curDate.iso,
        currentPeriodLabel: curDate.display,
        previousPeriodLabel: prevDate.display,
      });
      queryClient.setQueryData(["statement-meta", statementId], confirmedStatement);
      void queryClient.invalidateQueries({ queryKey: ["financial-statements"] });
      void queryClient.invalidateQueries({ queryKey: ["financial-statements-list"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-overview"] });

      // Continue directly to results; only run calculations & assessment (AI is triggered manually by user).
      goToStep(4);
      void handleRunCalculations();
    } catch (err: unknown) {
      const msg =
        (err as { message?: string })?.message ||
        "Không thể xác nhận chốt số liệu. Vui lòng kiểm tra lại.";
      setStepError(msg);
    } finally {
      setIsConfirming(false);
    }
  };

  const statements = useStatementStore((state) => state.statements);
  const setStatements = useStatementStore((state) => state.setStatements);
  const setActiveStatementId = useStatementStore((state) => state.setActiveStatementId);

  // Delete session modal state
  const [showDeleteSessionModal, setShowDeleteSessionModal] = useState(false);
  const [isDeletingSession, setIsDeletingSession] = useState(false);
  const [deleteSessionError, setDeleteSessionError] = useState<string | null>(null);

  const handleDeleteSession = async () => {
    try {
      setIsDeletingSession(true);
      setDeleteSessionError(null);

      await statementService.deleteStatement(statementId);

      await queryClient.invalidateQueries({ queryKey: ["financial-statements"] });
      await queryClient.invalidateQueries({ queryKey: ["financial-statements-list"] });
      await queryClient.invalidateQueries({ queryKey: ["dashboard-overview"] });

      const remaining = statements.filter((s) => s.id !== statementId);
      setStatements(remaining);
      if (remaining.length > 0) {
        setActiveStatementId(remaining[0].id);
      } else {
        setActiveStatementId(null);
      }

      setShowDeleteSessionModal(false);
      router.push("/statements");
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { message?: string } }; message?: string })?.response?.data?.message ||
        (err as { message?: string })?.message ||
        "Xóa phiên báo cáo thất bại.";
      setDeleteSessionError(msg);
    } finally {
      setIsDeletingSession(false);
    }
  };

  // Step 4: Trigger calculations, assessment, risk analysis, and AI.
  const [isCalculating, setIsCalculating] = useState(false);
  const [calculationError, setCalculationError] = useState<string | null>(null);
  const [aiLaunchError, setAiLaunchError] = useState<string | null>(null);
  const handleRunCalculations = async () => {
    setIsCalculating(true);
    setCalculationError(null);
    setAiLaunchError(null);
    setStepError(null);

    try {
      try {
        await pipelineService.triggerValidation(statementId);
        await pipelineService.triggerCalculation(statementId);
      } catch (err: unknown) {
        const msg =
          (err as { message?: string })?.message ||
          "Tính toán KPI thất bại. Vui lòng thử lại.";
        setCalculationError(msg);
        return;
      }

      try {
        await pipelineService.triggerAssessment(statementId);
        await pipelineService.triggerRiskAnalysis(statementId);
      } catch (err: unknown) {
        const msg =
          (err as { response?: { data?: { message?: string } }; message?: string })?.response?.data?.message ||
          (err as { message?: string })?.message ||
          "Đánh giá chỉ số và rủi ro thất bại. Vui lòng thử lại.";
        setCalculationError(msg);
      }

      await refetchOverview();
    } finally {
      setIsCalculating(false);
    }
  };

  // Step 4: AI Generation and Direct Editing
  const [isRegeneratingAI, setIsRegeneratingAI] = useState(false);
  const [isEditingComment, setIsEditingComment] = useState(false);
  const [directCommentText, setDirectCommentText] = useState("");
  const [initializedCommentForStatement, setInitializedCommentForStatement] =
    useState<number | null>(null);
  const [isSavingComment, setIsSavingComment] = useState(false);
  const [isSavingAnalysisResult, setIsSavingAnalysisResult] = useState(false);

  const handleStartEditingComment = () => {
    if (initializedCommentForStatement !== statementId) {
      setDirectCommentText(
        analysisOverview?.aiCommentary?.finalComment ||
        analysisOverview?.aiCommentary?.executiveSummary ||
        ""
      );
      setInitializedCommentForStatement(statementId);
    }
    setIsEditingComment(true);
  };

  const handleRegenerateAI = async () => {
    try {
      setIsRegeneratingAI(true);
      setStepError(null);
      setAiLaunchError(null);

      await pipelineService.generateAIByStatement(statementId);
      await refetchOverview();
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { message?: string } }; message?: string })?.response?.data?.message ||
        (err as { message?: string })?.message ||
        "Tạo nhận định AI thất bại.";
      if (
        msg.includes("currently in progress") ||
        msg.includes("đang tiến hành") ||
        msg.includes("PROCESSING")
      ) {
        // AI is already processing in background, refetch to trigger polling & spinner
        await refetchOverview();
      } else {
        setAiLaunchError(msg);
      }
    } finally {
      setIsRegeneratingAI(false);
    }
  };

  const handleCancelEditingComment = () => {
    setDirectCommentText(
      analysisOverview?.aiCommentary?.finalComment ||
      analysisOverview?.aiCommentary?.executiveSummary ||
      ""
    );
    setIsEditingComment(false);
  };

  const handleConfirmCommentChanges = async () => {
    if (
      !directCommentText.trim() ||
      isSavingComment ||
      isAiProcessing ||
      !isAiReadyForSave ||
      isCalculationProcessing ||
      !isCalculationReady ||
      calculationMessage
    ) {
      return;
    }
    try {
      setIsSavingComment(true);
      setStepError(null);

      await pipelineService.updateAIFinalCommentByStatement(statementId, directCommentText.trim());
      setDirectCommentText(directCommentText.trim());
      await refetchOverview();
      setIsEditingComment(false);
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { message?: string } }; message?: string })?.response?.data?.message ||
        (err as { message?: string })?.message ||
        "Xác nhận thay đổi nhận xét thất bại.";
      setStepError(msg);
    } finally {
      setIsSavingComment(false);
    }
  };

  const handleSaveAnalysisResult = async () => {
    if (
      isSavingComment ||
      isSavingAnalysisResult ||
      isCalculationProcessing
    ) {
      return;
    }

    try {
      setIsSavingAnalysisResult(true);
      setStepError(null);

      // Nếu người dùng đang mở khung nhập thủ công và đã gõ nội dung, lưu luôn nhận xét trước khi hoàn tất
      if (isEditingComment && directCommentText.trim()) {
        await pipelineService.updateAIFinalCommentByStatement(
          statementId,
          directCommentText.trim()
        );
      }
      setIsEditingComment(false);

      await statementService.finalizeStatement(statementId);
      await queryClient.invalidateQueries({ queryKey: ["financial-statements"] });
      await queryClient.invalidateQueries({ queryKey: ["financial-statements-list"] });
      await queryClient.invalidateQueries({ queryKey: ["dashboard-overview"] });
      await queryClient.invalidateQueries({ queryKey: ["statement-meta", statementId] });
      setActiveStatementId(statementId);
      router.push("/dashboard");
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { message?: string } }; message?: string })?.response?.data?.message ||
        (err as { message?: string })?.message ||
        "Lưu kết quả phân tích thất bại.";
      setStepError(msg);
    } finally {
      setIsSavingAnalysisResult(false);
    }
  };

  const aiGenerationStatus = analysisOverview?.aiCommentary?.aiGenerationStatus;
  const calculationStatus = analysisOverview?.dataStatuses?.calculationStatus;
  const isAiFailed = aiGenerationStatus === "FAILED" || Boolean(aiLaunchError);
  const isAiProcessing =
    isRegeneratingAI ||
    (!aiLaunchError &&
      (aiGenerationStatus === "PROCESSING" || aiGenerationStatus === "PENDING"));
  const isAiReadyForSave = !isAiProcessing;
  const isCalculationProcessing =
    isCalculating ||
    calculationStatus === "PROCESSING" ||
    calculationStatus === "PENDING";
  const isCalculationReady = calculationStatus === "READY";
  const calculationMessage =
    calculationError ||
    (calculationStatus === "STATEMENT_NOT_CONFIRMED"
      ? "BCTC chưa được xác nhận số liệu."
      : calculationStatus === "CALCULATION_NOT_AVAILABLE"
        ? "Chưa có kết quả tính toán KPI. Vui lòng thử lại."
        : null);
  const hasAnalysisComment = Boolean(
    analysisOverview?.aiCommentary?.finalComment?.trim() ||
    analysisOverview?.aiCommentary?.executiveSummary?.trim()
  );
  const resultKpis = CORE_KPI_DISPLAY.map(({ code, name }) => {
    const kpi = analysisOverview?.coreKpis?.find((item) => item.code === code);
    const safeThreshold = formatKpiThreshold(kpi?.safeThreshold, kpi?.unit ?? "");
    const warningThreshold = formatKpiThreshold(
      kpi?.warningThreshold,
      kpi?.unit ?? ""
    );
    const higherIsBetter = kpi?.direction === "HIGHER_IS_BETTER";
    const thresholdText = safeThreshold
      ? `Chuẩn ngành: ${higherIsBetter ? "≥" : "≤"} ${safeThreshold}${warningThreshold
        ? ` · Lưu ý: ${higherIsBetter ? "<" : ">"} ${warningThreshold}`
        : ""
      }`
      : "Chưa có ngưỡng ngành";

    return {
      code,
      name,
      kpi,
      value: formatKpiValue(kpi),
      style: KPI_STATUS_STYLES[kpi?.bandStatus ?? "INSUFFICIENT_DATA"],
      thresholdText,
    };
  });

  return (
    <div className="max-w-7xl mx-auto space-y-6 pb-12">
      {/* Thanh thông tin phiên BCTC & Nút Xóa phiên báo cáo */}
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white p-3.5 px-4 rounded-xl border border-slate-200 shadow-2xs">
        <div className="flex items-center gap-2.5 min-w-0">
          <FileText className="h-4 w-4 text-[#006c49] shrink-0" />
          <div className="flex items-center gap-2 min-w-0 flex-wrap">
            <span className="font-bold text-xs text-slate-800 font-mono truncate max-w-xs sm:max-w-md">
              {statement?.fileName || `BCTC #${statementId}`}
            </span>
            {/* <Badge variant="outline" className="text-[10px] font-semibold text-slate-600 bg-slate-50 border-slate-200">
              {statement?.accountingStandard || "Chuẩn mực Kế toán"}
            </Badge> */}
            {statement?.isDraft ? (
              <Badge variant="outline" className="text-[10px] font-bold bg-amber-50 text-amber-700 border-amber-300 gap-1">
                <Clock className="h-3 w-3 text-amber-500" />
                BẢN NHÁP (CHƯA LƯU)
              </Badge>
            ) : (
              <Badge variant="outline" className="text-[10px] font-bold bg-emerald-50 text-emerald-700 border-emerald-300 gap-1">
                <CheckCircle2 className="h-3 w-3 text-emerald-600" />
                CHÍNH THỨC
              </Badge>
            )}
            {/* <span className="text-[11px] text-slate-400">
              Kỳ: {currentPeriodText}
            </span> */}
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setDeleteSessionError(null);
              setShowDeleteSessionModal(true);
            }}
            className="h-7 text-xs font-semibold text-rose-600 border-rose-200 bg-white hover:bg-rose-50 hover:text-rose-700 hover:border-rose-300 gap-1.5 shadow-2xs"
            title={statement?.isDraft ? "Hủy bỏ bản nháp phân tích này" : "Xóa mềm phiên báo cáo này khỏi danh sách"}
          >
            <Trash2 className="h-3.5 w-3.5 text-rose-500" />
            {statement?.isDraft ? "Hủy bản nháp này" : "Xóa phiên báo cáo này"}
          </Button>
        </div>
      </div>

      {/* Thanh tiến trình 4 bước */}
      <PipelineStepper
        currentStep={currentStep}
        onStepClick={goToStep}
        firstNavigableStep={2}
      />

      {stepError && (
        <div className="p-3.5 rounded-lg bg-rose-50 border border-rose-200 flex items-start gap-2.5 text-xs text-rose-700 animate-in fade-in">
          <AlertCircle className="h-4 w-4 shrink-0 text-rose-600 mt-0.5" />
          <div className="flex-1 font-medium">{stepError}</div>
        </div>
      )}

      {/* 2. Step 2 Content: Bóc tách OCR Polling & Auto-Transition */}
      {currentStep === 2 && (
        <Card className="bg-white p-12 text-center max-w-xl mx-auto shadow-xs">
          <div className="space-y-6 flex flex-col items-center">
            <div className="relative">
              <div className={`h-20 w-20 rounded-full flex items-center justify-center border-2 ${statusData?.status === "FAILED"
                ? "bg-rose-50 text-rose-600 border-rose-200"
                : "bg-emerald-50 text-[#006c49] border-emerald-200 animate-pulse"
                }`}>
                {statusData?.status === "FAILED" ? (
                  <AlertCircle className="h-10 w-10" />
                ) : (
                  <Cpu className="h-10 w-10" />
                )}
              </div>
              {statusData?.status !== "FAILED" && (
                <span className="absolute top-0 right-0 h-4 w-4 rounded-full bg-[#006c49] animate-ping" />
              )}
            </div>

            <div className="space-y-2">
              <h3 className="text-lg font-bold text-slate-900">
                {statusData?.status === "FAILED"
                  ? "Bóc tách OCR không thành công"
                  : statusData?.status === "REVIEWING_DATA" || statusData?.status === "COMPLETED"
                    ? "Bóc tách OCR thành công! Đang chuyển tiếp..."
                    : "Đang Bóc tách Dữ liệu BCTC qua OCR"}
              </h3>
            </div>

            <div className="w-full bg-slate-100 h-2 rounded-full overflow-hidden">
              <div
                className={`h-full rounded-full transition-all duration-500 ${statusData?.status === "FAILED"
                  ? "bg-rose-500 w-full"
                  : statusData?.status === "REVIEWING_DATA" || statusData?.status === "COMPLETED"
                    ? "bg-[#006c49] w-full"
                    : statusData?.status === "PROCESSING"
                      ? "bg-[#006c49] w-3/4 animate-pulse"
                      : "bg-[#006c49] w-1/3 animate-pulse"
                  }`}
              />
            </div>

            <div className="flex items-center gap-2 text-xs text-slate-500">
              {statusData?.status === "FAILED" ? (
                <span className="text-rose-600 font-semibold">Trạng thái: FAILED</span>
              ) : (
                <>
                  <Clock className="h-3.5 w-3.5 animate-spin text-[#006c49]" />
                  <span>
                    Trạng thái: <strong>{statusData?.status || "QUEUED"}</strong>
                  </span>
                </>
              )}
            </div>

            {statusData?.status === "FAILED" && (
              <Button
                onClick={handleRetryExtract}
                disabled={isRetryingOcr}
                className="bg-[#006c49] hover:bg-[#00563a] text-white shadow-xs font-semibold px-6"
              >
                {isRetryingOcr ? (
                  <>
                    <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                    Đang kết nối lại OCR...
                  </>
                ) : (
                  <>
                    <RotateCw className="h-4 w-4 mr-2" />
                    Thử lại bóc tách OCR
                  </>
                )}
              </Button>
            )}
          </div>
        </Card>
      )}

      {/* 3. Step 3 Content: Split Screen (Editable Table on Left, Original Document Viewer on Right) */}
      {currentStep === 3 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {/* Left Column: Editable Table & Confirm Action */}
          <Card className="bg-white flex flex-col h-[750px] shadow-xs">
            <CardHeader className="py-3 px-4 border-b border-slate-100 flex flex-col gap-2.5">
              <div className="flex flex-row items-center justify-between">
                <div>
                  <CardTitle className="text-xs font-bold uppercase tracking-wider text-slate-700">
                    Đối Soát Chỉ Tiêu Kế Toán (Draft Data)
                  </CardTitle>
                  <CardDescription className="text-[11px]">
                    Kiểm tra và chỉnh sửa trực tiếp giá trị trích xuất đối chiếu với tài liệu gốc bên phải
                  </CardDescription>
                </div>
                <div className="flex items-center gap-1.5 flex-wrap justify-end">
                  <span className="text-[10px] font-medium text-slate-500 bg-slate-100 px-2 py-0.5 rounded border border-slate-200">
                    Tổng: <strong className="text-slate-800">{editableItems.length}</strong>
                  </span>
                  <span className="text-[10px] font-medium text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                    Khớp chuẩn: <strong>{matchedCount}</strong>
                  </span>
                  {reviewCount > 0 && (
                    <span className="text-[10px] font-medium text-amber-700 bg-amber-50 px-2 py-0.5 rounded border border-amber-200">
                      Chưa chuẩn hóa: <strong>{reviewCount}</strong>
                    </span>
                  )}
                </div>
              </div>

              {/* Xác nhận kỳ báo cáo (Báo cáo năm / quý - Kỳ hiện tại & Kỳ trước DD/MM/YYYY) */}
              <div className="rounded-lg border border-slate-200 bg-slate-50/80 p-2.5 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 text-[11px] font-semibold text-slate-700">
                    <Calendar className="h-3.5 w-3.5 text-[#006c49]" />
                    <span>Xác nhận kỳ báo cáo</span>
                    {isStatementConfirmed && (
                      <span className="text-[10px] font-medium text-emerald-700 bg-emerald-50 border border-emerald-200 px-1.5 py-0.5 rounded">
                        Đã khóa
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-1.5">
                    <div className="inline-flex rounded-md border border-slate-200 bg-white p-0.5">
                      <button
                        type="button"
                        disabled={isStatementConfirmed || !statement}
                        onClick={() => {
                          setUserEditedPeriod(true);
                          setReportPeriodType("ANNUAL");
                          const yr = parsedCurrentDate?.year ?? statement?.fiscalYear ?? new Date().getFullYear();
                          setCurrentPeriodDate(`31/12/${yr}`);
                          setPreviousPeriodDate(`01/01/${yr}`);
                        }}
                        className={`px-2.5 py-0.5 text-[11px] font-medium rounded transition-colors ${reportPeriodType === "ANNUAL"
                          ? "bg-[#006c49] text-white"
                          : "text-slate-600 hover:bg-slate-100"
                          } disabled:opacity-60`}
                      >
                        Báo cáo năm
                      </button>
                      <button
                        type="button"
                        disabled={isStatementConfirmed || !statement}
                        onClick={() => {
                          setUserEditedPeriod(true);
                          setReportPeriodType("QUARTERLY");
                          const yr = parsedCurrentDate?.year ?? statement?.fiscalYear ?? new Date().getFullYear();
                          setCurrentPeriodDate(getQuarterEndDateDisplay(reportQuarter, yr));
                          setPreviousPeriodDate(`01/01/${yr}`);
                        }}
                        className={`px-2.5 py-0.5 text-[11px] font-medium rounded transition-colors ${reportPeriodType === "QUARTERLY"
                          ? "bg-[#006c49] text-white"
                          : "text-slate-600 hover:bg-slate-100"
                          } disabled:opacity-60`}
                      >
                        Báo cáo quý
                      </button>
                    </div>
                    {reportPeriodType === "QUARTERLY" && (
                      <select
                        aria-label="Chọn quý báo cáo"
                        value={reportQuarter}
                        disabled={isStatementConfirmed || !statement}
                        onChange={(e) => {
                          setUserEditedPeriod(true);
                          const nextQ = Number.parseInt(e.target.value, 10);
                          setReportQuarter(nextQ);
                          const yr = parsedCurrentDate?.year ?? statement?.fiscalYear ?? new Date().getFullYear();
                          setCurrentPeriodDate(getQuarterEndDateDisplay(nextQ, yr));
                          setPreviousPeriodDate(`01/01/${yr}`);
                        }}
                        className="h-7 rounded-md border border-slate-200 bg-white px-2 text-xs text-slate-800 focus:outline-none focus:ring-1 focus:ring-[#006c49] disabled:opacity-60"
                      >
                        <option value={1}>Quý 1</option>
                        <option value={2}>Quý 2</option>
                        <option value={3}>Quý 3</option>
                        <option value={4}>Quý 4</option>
                      </select>
                    )}
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  <div className="flex items-center gap-1.5">
                    <span className="text-[11px] font-medium text-slate-600 whitespace-nowrap w-20">
                      Kỳ hiện tại:
                    </span>
                    <Input
                      type="text"
                      aria-label="Ngày kỳ hiện tại"
                      placeholder="VD: 31/03/2026"
                      value={currentPeriodDate}
                      disabled={isStatementConfirmed || !statement}
                      onChange={(e) => {
                        setUserEditedPeriod(true);
                        const val = e.target.value;
                        setCurrentPeriodDate(val);
                        const parsed = parseVietnameseDate(val);
                        if (parsed) {
                          setReportQuarter(Math.ceil(parsed.month / 3));
                        }
                      }}
                      onBlur={() => {
                        const parsed = parseVietnameseDate(currentPeriodDate);
                        if (parsed) {
                          setCurrentPeriodDate(parsed.display);
                        }
                      }}
                      className="h-7 text-xs font-mono bg-white flex-1"
                    />
                  </div>

                  <div className="flex items-center gap-1.5">
                    <span className="text-[11px] font-medium text-slate-600 whitespace-nowrap w-20">
                      Kỳ trước:
                    </span>
                    <Input
                      type="text"
                      aria-label="Ngày kỳ trước"
                      placeholder="VD: 01/01/2026"
                      value={previousPeriodDate}
                      disabled={isStatementConfirmed || !statement}
                      onChange={(e) => {
                        setUserEditedPeriod(true);
                        setPreviousPeriodDate(e.target.value);
                      }}
                      onBlur={() => {
                        const parsed = parseVietnameseDate(previousPeriodDate);
                        if (parsed) {
                          setPreviousPeriodDate(parsed.display);
                        }
                      }}
                      className="h-7 text-xs font-mono bg-white flex-1"
                    />
                  </div>
                </div>
              </div>

              {/* Filters & Search */}
              <div className="flex flex-col sm:flex-row gap-2 pt-1 border-t border-slate-100">
                <div className="relative flex-1">
                  <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-400" />
                  <Input
                    placeholder="Tìm theo mã số, tên chỉ tiêu..."
                    value={itemSearchQuery}
                    onChange={(e) => setItemSearchQuery(e.target.value)}
                    className="h-8 pl-8 pr-7 text-xs bg-slate-50/70"
                  />
                  {itemSearchQuery && (
                    <button
                      type="button"
                      onClick={() => setItemSearchQuery("")}
                      className="absolute right-2 top-2 text-slate-400 hover:text-slate-600"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  )}
                </div>
                <div className="flex items-center gap-1 overflow-x-auto pb-0.5 scrollbar-thin">
                  <button
                    type="button"
                    onClick={() => setFilterCategory("ALL")}
                    className={`px-2.5 py-1 rounded text-[11px] font-medium transition-colors whitespace-nowrap ${filterCategory === "ALL"
                      ? "bg-[#006c49] text-white"
                      : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                      }`}
                  >
                    Tất cả ({editableItems.length})
                  </button>
                  <button
                    type="button"
                    onClick={() => setFilterCategory("BALANCE_SHEET")}
                    className={`px-2.5 py-1 rounded text-[11px] font-medium transition-colors whitespace-nowrap ${filterCategory === "BALANCE_SHEET"
                      ? "bg-[#006c49] text-white"
                      : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                      }`}
                  >
                    Bảng CĐKT ({bsCount})
                  </button>
                  <button
                    type="button"
                    onClick={() => setFilterCategory("INCOME_STATEMENT")}
                    className={`px-2.5 py-1 rounded text-[11px] font-medium transition-colors whitespace-nowrap ${filterCategory === "INCOME_STATEMENT"
                      ? "bg-[#006c49] text-white"
                      : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                      }`}
                  >
                    Kết quả KD ({isCount})
                  </button>
                  <button
                    type="button"
                    onClick={() => setFilterCategory("CASH_FLOW_STATEMENT")}
                    className={`px-2.5 py-1 rounded text-[11px] font-medium transition-colors whitespace-nowrap ${filterCategory === "CASH_FLOW_STATEMENT"
                      ? "bg-[#006c49] text-white"
                      : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                      }`}
                  >
                    Lưu chuyển TT ({cfCount})
                  </button>
                  {reviewCount > 0 && (
                    <button
                      type="button"
                      onClick={() => setFilterCategory("NEEDS_REVIEW")}
                      className={`px-2.5 py-1 rounded text-[11px] font-medium transition-colors whitespace-nowrap ${filterCategory === "NEEDS_REVIEW"
                        ? "bg-amber-600 text-white"
                        : "bg-amber-50 text-amber-700 hover:bg-amber-100 border border-amber-200"
                        }`}
                    >
                      Cần rà soát ({reviewCount})
                    </button>
                  )}
                </div>
              </div>
            </CardHeader>

            <CardContent className="flex-1 p-0 overflow-auto">
              <table className="w-full text-xs min-w-[620px]">
                <thead className="bg-slate-50 sticky top-0 border-b text-slate-500 font-semibold z-10 shadow-2xs">
                  <tr>
                    <th className="p-2.5 text-left w-14 shrink-0">Mã số</th>
                    <th className="p-2.5 text-left w-44 sm:w-52">Tên chỉ tiêu</th>
                    {/* BỎ CỘT TRẠNG THÁI THEO YÊU CẦU */}
                    <th className="p-2.5 text-right w-56 sm:w-64 min-w-[210px]">
                      <div className="font-semibold text-slate-700 truncate" title={currentPeriodText}>
                        {currentPeriodText}
                      </div>
                      <div className="text-[10px] text-slate-400 font-normal">
                        ({statement?.unit || "VND"})
                      </div>
                    </th>
                    <th className="p-2.5 text-right w-56 sm:w-64 min-w-[210px]">
                      <div className="font-semibold text-slate-700 truncate" title={previousPeriodText}>
                        {previousPeriodText}
                      </div>
                      <div className="text-[10px] text-slate-400 font-normal">
                        ({statement?.unit || "VND"})
                      </div>
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {isItemsLoading ? (
                    <tr>
                      <td colSpan={4} className="p-8 text-center text-slate-400">
                        <Loader2 className="h-6 w-6 animate-spin mx-auto text-[#006c49] mb-2" />
                        Đang tải danh sách chỉ tiêu bóc tách từ OCR...
                      </td>
                    </tr>
                  ) : filteredItems.length > 0 ? (
                    filteredItems.map((item) => (
                      <tr key={item.id} className="hover:bg-slate-50/80 transition-colors">
                        <td className="p-2.5 font-mono font-bold text-slate-600 w-14 shrink-0">
                          {item.code || "—"}
                        </td>
                        <td className="p-2.5 w-44 sm:w-52">
                          <div className="font-medium text-slate-800 leading-snug">
                            <div className="flex items-center gap-1.5">
                              <span className="line-clamp-2" title={item.label}>
                                {item.label}
                              </span>
                              {item.isDraftModified && (
                                <span
                                  className="inline-block w-1.5 h-1.5 rounded-full bg-amber-500 shrink-0"
                                  title="Đã chỉnh sửa thủ công"
                                />
                              )}
                            </div>
                          </div>
                          {item.rawLabel && item.rawLabel !== item.label && (
                            <div className="text-[10px] text-slate-400 truncate max-w-[190px]" title={item.rawLabel}>
                              OCR: {item.rawLabel}
                            </div>
                          )}
                        </td>
                        {/* BỎ CỘT TRẠNG THÁI - TĂNG KÍCH THƯỚC CỘT VÀ BỎ BUTTON TĂNG GIẢM */}
                        <td className="p-2.5 text-right w-56 sm:w-64 min-w-[210px] align-top">
                          <Input
                            type="text"
                            inputMode="decimal"
                            placeholder="0"
                            value={
                              typeof item.currentValue === "string"
                                ? item.currentValue
                                : formatEditableValue(item.currentValue ?? item.current)
                            }
                            onFocus={() =>
                              setFocusedValueField(`${item.id}:currentValue`)
                            }
                            onBlur={() =>
                              handleItemValueBlur(item.id, "currentValue", item.currentValue)
                            }
                            onChange={(e) =>
                              handleItemValueChange(item.id, "currentValue", e.target.value)
                            }
                            disabled={isStatementConfirmed || !statement}
                            aria-invalid={Boolean(itemInputErrors[`${item.id}:currentValue`])}
                            className={`h-8 text-right text-xs font-mono font-semibold px-2.5 w-full tracking-tight [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none ${
                              itemInputErrors[`${item.id}:currentValue`]
                                ? "border-rose-400 bg-rose-50/40 focus-visible:ring-rose-400"
                                : item.isDraftModified
                                  ? "border-amber-300 bg-amber-50/30"
                                  : ""
                            }`}
                          />
                          {itemInputErrors[`${item.id}:currentValue`] && (
                            <div className="mt-1 text-[10px] text-rose-600 text-right leading-tight">
                              {itemInputErrors[`${item.id}:currentValue`]}
                            </div>
                          )}
                        </td>
                        <td className="p-2.5 text-right w-56 sm:w-64 min-w-[210px] align-top">
                          <Input
                            type="text"
                            inputMode="decimal"
                            placeholder="0"
                            value={
                              typeof item.previousValue === "string"
                                ? item.previousValue
                                : formatEditableValue(item.previousValue ?? item.previous)
                            }
                            onFocus={() =>
                              setFocusedValueField(`${item.id}:previousValue`)
                            }
                            onBlur={() =>
                              handleItemValueBlur(item.id, "previousValue", item.previousValue)
                            }
                            onChange={(e) =>
                              handleItemValueChange(item.id, "previousValue", e.target.value)
                            }
                            disabled={isStatementConfirmed || !statement}
                            aria-invalid={Boolean(itemInputErrors[`${item.id}:previousValue`])}
                            className={`h-8 text-right text-xs font-mono px-2.5 w-full tracking-tight [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none ${
                              itemInputErrors[`${item.id}:previousValue`]
                                ? "border-rose-400 bg-rose-50/40 focus-visible:ring-rose-400"
                                : item.isDraftModified
                                  ? "border-amber-300 bg-amber-50/30"
                                  : ""
                            }`}
                          />
                          {itemInputErrors[`${item.id}:previousValue`] && (
                            <div className="mt-1 text-[10px] text-rose-600 text-right leading-tight">
                              {itemInputErrors[`${item.id}:previousValue`]}
                            </div>
                          )}
                        </td>
                      </tr>
                    ))
                  ) : editableItems.length > 0 ? (
                    <tr>
                      <td colSpan={4} className="p-8 text-center text-slate-400">
                        <AlertCircle className="h-7 w-7 mx-auto mb-2 text-slate-300" />
                        <p className="font-semibold text-xs text-slate-600">
                          Không tìm thấy chỉ tiêu nào phù hợp với bộ lọc
                        </p>
                        <p className="text-[11px] text-slate-400 mt-1 mb-3">
                          Thử đổi từ khóa tìm kiếm hoặc bấm &quot;Tất cả&quot;.
                        </p>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => {
                            setFilterCategory("ALL");
                            setItemSearchQuery("");
                          }}
                          className="text-xs h-7"
                        >
                          Xóa bộ lọc
                        </Button>
                      </td>
                    </tr>
                  ) : (
                    <tr>
                      <td colSpan={4} className="p-8 text-center text-slate-400">
                        <AlertCircle className="h-8 w-8 mx-auto mb-2 text-slate-300" />
                        <p className="font-semibold text-xs text-slate-600">
                          Chưa có chỉ tiêu nào được bóc tách từ tài liệu này
                        </p>
                        <p className="text-[11px] text-slate-400 mt-1">
                          Vui lòng bấm &quot;Thử lại OCR&quot; ở Bước 2 để quét lại bảng tài chính.
                        </p>
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </CardContent>

            <div className="p-3 border-t border-slate-100 bg-slate-50 flex items-center justify-between">
              <Button
                variant="outline"
                size="sm"
                onClick={() => goToStep(2)}
                className="text-xs"
              >
                <ArrowLeft className="h-3.5 w-3.5 mr-1" />
                Quay lại Bước 2
              </Button>

              {isStatementConfirmed ? (
                <Button
                  onClick={() => goToStep(4)}
                  className="bg-[#006c49] hover:bg-[#00563a] text-white text-xs font-semibold h-8 shadow-xs"
                >
                  Phân tích
                  <ArrowRight className="h-3.5 w-3.5 ml-1.5" />
                </Button>
              ) : (
                <Button
                  onClick={handleConfirmStatement}
                  disabled={isConfirming || !statement}
                  className="bg-[#006c49] hover:bg-[#00563a] text-white text-xs font-semibold h-8 shadow-xs"
                >
                  {isConfirming ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 mr-1.5 animate-spin" />
                      Đang khóa dữ liệu...
                    </>
                  ) : (
                    <>
                      <CheckCircle2 className="h-3.5 w-3.5 mr-1.5" />
                      Xác nhận số liệu
                    </>
                  )}
                </Button>
              )}
            </div>
          </Card>

          {/* Right Column: Original Uploaded Document Viewer */}
          <Card className="bg-white flex flex-col h-[750px] shadow-xs overflow-hidden">
            <CardHeader className="py-2.5 px-4 border-b border-slate-100 flex flex-row items-center justify-between bg-slate-50/70">
              <div className="flex items-center gap-2 min-w-0">
                <FileText className="h-4 w-4 text-[#006c49] shrink-0" />
                <div className="min-w-0">
                  <CardTitle className="text-xs font-bold uppercase tracking-wider text-slate-700 truncate">
                    Tài liệu BCTC Gốc (Bản Scan / Upload)
                  </CardTitle>
                  <CardDescription className="text-[11px] truncate text-slate-500">
                    {statement?.fileName || "Tài liệu BCTC"}
                    {statement?.fileSize
                      ? ` • ${(statement.fileSize / (1024 * 1024)).toFixed(2)} MB`
                      : ""}
                    {statement?.accountingStandard
                      ? ` • ${statement.accountingStandard}`
                      : ""}
                  </CardDescription>
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                {filePreviewUrl && (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => window.open(filePreviewUrl, "_blank")}
                    className="text-xs h-7 px-2.5 text-[#006c49] hover:bg-emerald-50 border-emerald-200"
                    title="Mở tài liệu gốc ở tab trình duyệt mới"
                  >
                    <ExternalLink className="h-3.5 w-3.5 mr-1" />
                    Mở tab mới
                  </Button>
                )}
              </div>
            </CardHeader>

            <CardContent className="flex-1 p-0 bg-slate-100 relative overflow-hidden flex flex-col">
              {isManualEntry ? (
                <div className="flex flex-col items-center justify-center h-full text-slate-500 p-8 text-center space-y-1">
                  <p className="text-xs font-semibold text-slate-700">Báo cáo nhập thủ công</p>
                  <p className="text-[11px] text-slate-400 max-w-xs">Không có tài liệu gốc. Hãy nhập trực tiếp các chỉ số ở bảng bên trái.</p>
                </div>
              ) : filePreviewUrl ? (
                <iframe
                  src={filePreviewUrl}
                  className="w-full h-full border-0 bg-white"
                  title="Tài liệu BCTC gốc"
                />
              ) : (
                <div className="flex flex-col items-center justify-center h-full text-slate-400 p-8 text-center space-y-2">
                  {fileView.error ? (<button type="button" onClick={fileView.reload} className="text-xs text-red-600 underline">{fileView.error}</button>) : (<Loader2 className="h-8 w-8 animate-spin text-[#006c49]" />)}
                  <p className="text-xs font-medium text-slate-600">
                    Đang chuẩn bị hiển thị tài liệu gốc...
                  </p>
                  <p className="text-[11px] text-slate-400 max-w-xs">
                    Tài liệu tải lên sẽ được hiển thị trực tiếp tại đây để đối soát song song cùng bảng chỉ số bên trái.
                  </p>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {/* Bước 4: Kết quả phân tích và nhận xét AI */}
      {currentStep === 4 && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold text-slate-900">
              Bước 4: Kết quả phân tích và nhận xét
            </h2>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {/* Left: Summary Ratios */}
            <Card className="bg-white p-5 space-y-4 shadow-xs">
              <CardTitle className="text-xs font-bold uppercase tracking-wider text-slate-700">
                Bốn chỉ số tài chính cốt lõi
              </CardTitle>

              {isOverviewError && (
                <div className="flex items-start justify-between gap-3 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
                  <span>
                    {overviewError instanceof Error
                      ? overviewError.message
                      : "Không tải được kết quả phân tích."}
                  </span>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => refetchOverview()}
                    className="h-7 shrink-0 border-rose-300 text-rose-700"
                  >
                    Thử tải lại
                  </Button>
                </div>
              )}

              {isOverviewLoading && (
                <div className="flex items-center gap-2 rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
                  <Loader2 className="h-4 w-4 animate-spin text-[#006c49]" />
                  Đang tải kết quả phân tích...
                </div>
              )}

              {calculationMessage && (
                <div className="flex items-start justify-between gap-3 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
                  <span>{calculationMessage}</span>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={handleRunCalculations}
                    disabled={isCalculationProcessing}
                    className="h-7 shrink-0 border-rose-300 text-rose-700"
                  >
                    {isCalculationProcessing ? "Đang tính..." : "Thử lại"}
                  </Button>
                </div>
              )}

              {isCalculationProcessing && (
                <div className="flex items-center gap-2 rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
                  <Loader2 className="h-4 w-4 animate-spin text-[#006c49]" />
                  Đang tính các chỉ số tài chính...
                </div>
              )}

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {resultKpis.map(({ code, name, kpi, value, style, thresholdText }) => (
                  <div
                    key={code}
                    className={`min-h-28 rounded-lg border p-3 ${style}`}
                  >
                    <div className="text-xs font-bold leading-snug text-slate-800">{name}</div>
                    <div className="mt-2 font-mono text-2xl font-extrabold tracking-tight">
                      {value}
                    </div>
                    <div className="mt-1 text-[10px] font-medium text-slate-600">
                      {kpi ? thresholdText : "Đang chờ dữ liệu"}
                    </div>
                  </div>
                ))}
              </div>
            </Card>

            {/* Right: AI Commentary with Regenerate & Direct Editing */}
            <Card className="bg-white p-5 space-y-4 border-2 border-emerald-500/40 shadow-xs">
              <div className="flex items-center justify-between flex-wrap gap-2">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-[#006c49]" />
                  <CardTitle className="text-xs font-bold uppercase tracking-wider text-[#006c49]">
                    Nhận định AI
                  </CardTitle>
                </div>

                <div className="flex items-center gap-2 flex-wrap">
                  {/* Nút Tạo lại nhận xét AI */}
                  {(() => {
                    return (
                      <>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={handleRegenerateAI}
                          disabled={isAiProcessing || isCalculationProcessing || !isCalculationReady}
                          className="h-7 text-xs font-semibold text-[#006c49] border-emerald-300 hover:bg-emerald-50 gap-1"
                          title="Chạy phân tích AI dựa trên các tỷ số tài chính đã tính toán"
                        >
                          <RotateCw className={`h-3 w-3 ${isAiProcessing ? "animate-spin" : ""}`} />
                          {isAiProcessing
                            ? "Đang phân tích..."
                            : analysisOverview?.aiCommentary?.executiveSummary
                              ? "Tạo lại nhận xét AI"
                              : "Phân tích AI"}
                        </Button>

                        {/* Nút Nhập thủ công / Chỉnh sửa trực tiếp */}
                        {!isEditingComment ? (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={handleStartEditingComment}
                            disabled={isAiProcessing || isCalculationProcessing || !isCalculationReady}
                            className="h-7 text-xs font-semibold text-slate-700 border-slate-300 hover:bg-slate-50 gap-1"
                          >
                            <Edit3 className="h-3 w-3 text-[#006c49]" />
                            {hasAnalysisComment ? "Chỉnh sửa" : "Nhập thủ công"}
                          </Button>
                        ) : (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={handleCancelEditingComment}
                            disabled={isSavingComment}
                            className="h-7 text-xs text-slate-600 gap-1"
                          >
                            <X className="h-3 w-3" />
                            Đóng
                          </Button>
                        )}

                        <Badge
                          variant={
                            isAiFailed
                              ? "destructive"
                              : hasAnalysisComment
                                ? "safe"
                                : isAiProcessing
                                  ? "warning"
                                  : "outline"
                          }
                        >
                          {isAiFailed
                            ? aiLaunchError
                              ? "LỖI KHỞI CHẠY"
                              : "LỖI PHÂN TÍCH"
                            : hasAnalysisComment
                              ? analysisOverview?.aiCommentary?.executiveSummary
                                ? "COMPLETED"
                                : "NHẬP THỦ CÔNG"
                              : isAiProcessing
                                ? "ĐANG XỬ LÝ..."
                                : "CHƯA PHÂN TÍCH"}
                        </Badge>
                      </>
                    );
                  })()}
                </div>
              </div>

              {aiLaunchError && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                  {aiLaunchError} Bạn có thể nhập nhận xét thủ công để tiếp tục.
                </div>
              )}

              {/* Form Chỉnh sửa trực tiếp */}
              {isEditingComment ? (
                <div className="space-y-3 bg-slate-50/70 p-3.5 rounded-xl border border-slate-200 animate-in fade-in">
                  <div className="flex items-center justify-between">
                    <label className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                      <Edit3 className="h-3.5 w-3.5 text-[#006c49]" />
                      Chỉnh sửa trực tiếp nhận xét:
                    </label>
                    {analysisOverview?.aiCommentary?.executiveSummary && (
                      <button
                        type="button"
                        onClick={() => setDirectCommentText(analysisOverview.aiCommentary?.executiveSummary || "")}
                        className="text-[11px] text-[#006c49] hover:underline flex items-center gap-1"
                        title="Điền lại nhận định ban đầu của AI"
                      >
                        <RotateCcw className="h-3 w-3" />
                        Lấy lại gốc AI
                      </button>
                    )}
                  </div>

                  <textarea
                    rows={6}
                    value={directCommentText}
                    onChange={(e) => setDirectCommentText(e.target.value)}
                    placeholder="Nhập nội dung nhận xét hoặc điều chỉnh nhận định..."
                    className="w-full rounded-lg border border-slate-300 p-3 text-xs leading-relaxed text-slate-900 bg-white focus:outline-none focus:ring-1 focus:ring-[#006c49] font-medium"
                  />

                  <div className="flex items-center justify-between pt-1">
                    <span className="text-[11px] text-slate-400">
                      {directCommentText.length} ký tự
                    </span>

                    <div className="flex items-center gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={handleCancelEditingComment}
                        disabled={isSavingComment}
                        className="h-7 text-xs"
                      >
                        Hủy
                      </Button>

                      <Button
                        size="sm"
                        onClick={handleConfirmCommentChanges}
                        disabled={
                          isSavingComment ||
                          isAiProcessing ||
                          !isAiReadyForSave ||
                          isCalculationProcessing ||
                          !isCalculationReady ||
                          Boolean(calculationMessage) ||
                          !directCommentText.trim()
                        }
                        className="h-7 text-xs font-semibold bg-[#006c49] hover:bg-[#00563a] text-white shadow-xs"
                      >
                        {isSavingComment ? (
                          <>
                            <Loader2 className="h-3 w-3 mr-1 animate-spin" />
                            Đang xác nhận...
                          </>
                        ) : (
                          <>
                            <Check className="h-3 w-3 mr-1" />
                            Xác nhận
                          </>
                        )}
                      </Button>
                    </div>
                  </div>
                </div>
              ) : null}

              {/* View Mode */}
              <div className="space-y-3 text-xs text-slate-700 leading-relaxed">
                {analysisOverview?.aiCommentary?.finalComment &&
                  analysisOverview.aiCommentary.finalComment !== analysisOverview.aiCommentary.executiveSummary ? (
                  <div className="p-3 rounded-lg bg-emerald-50/80 border border-emerald-200 text-slate-800">
                    <div className="font-bold text-[#006c49] mb-1">• Nhận định đã chỉnh sửa bởi Chuyên viên:</div>
                    <p className="font-medium">{analysisOverview.aiCommentary.finalComment}</p>
                  </div>
                ) : null}

                {analysisOverview?.aiCommentary?.aiGenerationStatus === "PROCESSING" ||
                  analysisOverview?.aiCommentary?.aiGenerationStatus === "PENDING" ||
                  isRegeneratingAI ? (
                  <div className="py-8 text-center space-y-3 bg-emerald-50/50 rounded-xl border border-emerald-200">
                    <Loader2 className="h-8 w-8 text-[#006c49] mx-auto animate-spin" />
                    <div className="space-y-1">
                      <p className="font-bold text-slate-800 text-sm">
                        AI đang phân tích và tổng hợp nhận định tài chính...
                      </p>
                      <p className="text-xs text-slate-500 max-w-md mx-auto">
                        Hệ thống đang đối chiếu 14 chỉ số tài chính, ma trận rủi ro và tiêu chuẩn kiểm định. Quá trình xử lý nền đang diễn ra và màn hình sẽ tự động cập nhật ngay khi hoàn tất.
                      </p>
                    </div>
                    <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-100 text-emerald-800 text-xs font-medium">
                      <Clock className="h-3.5 w-3.5 animate-pulse" />
                      Tự động làm mới khi có kết quả
                    </div>
                  </div>
                ) : analysisOverview?.aiCommentary?.executiveSummary ? (
                  <>
                    <p>
                      <strong>• Tóm tắt điều hành:</strong>{" "}
                      {analysisOverview.aiCommentary.executiveSummary}
                    </p>
                    {analysisOverview.aiCommentary.strengths && analysisOverview.aiCommentary.strengths.length > 0 && (
                      <p>
                        <strong>• Điểm mạnh cốt lõi:</strong>{" "}
                        {analysisOverview.aiCommentary.strengths.map((s) => s.description || s.detail || s.title).join("; ")}
                      </p>
                    )}
                    {analysisOverview.aiCommentary.recommendations && analysisOverview.aiCommentary.recommendations.length > 0 && (
                      <p>
                        <strong>• Khuyến nghị hành động:</strong>{" "}
                        {analysisOverview.aiCommentary.recommendations.map((r) => r.description || r.action || r.title).join("; ")}
                      </p>
                    )}

                    {!isEditingComment && (
                      <div className="pt-2">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={handleStartEditingComment}
                          className="h-7 text-xs text-slate-700 border-slate-200 hover:bg-slate-50 gap-1.5"
                        >
                          <Edit3 className="h-3 w-3 text-[#006c49]" />
                          Chỉnh sửa trực tiếp nhận xét này
                        </Button>
                      </div>
                    )}
                  </>
                ) : analysisOverview?.aiCommentary?.aiGenerationStatus === "FAILED" ? (
                  <div className="py-6 text-center text-slate-500 space-y-3 bg-amber-50/50 rounded-xl border border-amber-200">
                    <AlertTriangle className="h-7 w-7 text-amber-600 mx-auto" />
                    <p className="font-semibold text-slate-800 text-xs">
                      Phiên phân tích AI trước đó chưa hoàn tất hoặc bị gián đoạn
                    </p>
                    <p className="text-[11px] text-slate-500 max-w-xs mx-auto">
                      Bạn có thể bấm nút bên dưới để hệ thống khởi tạo lại quy trình phân tích và nhận định.
                    </p>
                    <Button
                      size="sm"
                      onClick={handleRegenerateAI}
                      disabled={isRegeneratingAI}
                      className="bg-[#006c49] hover:bg-[#00563a] text-white text-xs font-semibold h-8 shadow-xs"
                    >
                      <RotateCw className="h-3.5 w-3.5 mr-1.5" />
                      Thử tạo lại nhận định AI
                    </Button>
                  </div>
                ) : analysisOverview?.aiCommentary?.finalComment ? (
                  !isEditingComment ? (
                    <div className="pt-1">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={handleStartEditingComment}
                        className="h-7 text-xs text-slate-700 border-slate-200 hover:bg-slate-50 gap-1.5"
                      >
                        <Edit3 className="h-3 w-3 text-[#006c49]" />
                        Chỉnh sửa nhận xét
                      </Button>
                    </div>
                  ) : null
                ) : !isEditingComment ? (
                  <div className="py-6 text-center text-slate-400 space-y-3">
                    <Sparkles className="h-7 w-7 text-[#006c49] mx-auto" />
                    <p className="font-semibold text-slate-600 text-xs">
                      Chưa có nhận xét cho phiên BCTC này
                    </p>
                    <p className="text-[11px] text-slate-400 max-w-xs mx-auto">
                      Chọn phân tích tự động bằng AI hoặc nhập nhận xét thủ công của chuyên viên.
                    </p>
                    <div className="flex items-center justify-center gap-2 flex-wrap">
                      <Button
                        size="sm"
                        onClick={handleRegenerateAI}
                        disabled={isAiProcessing || isCalculationProcessing || !isCalculationReady}
                        className="bg-[#006c49] hover:bg-[#00563a] text-white text-xs font-semibold h-8 shadow-xs"
                      >
                        <Sparkles className="h-3.5 w-3.5 mr-1.5" />
                        {isAiProcessing ? "Đang phân tích..." : "Phân tích AI"}
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={handleStartEditingComment}
                        disabled={isAiProcessing || isCalculationProcessing || !isCalculationReady}
                        className="text-xs font-semibold h-8 text-slate-700 border-slate-300 hover:bg-slate-50"
                      >
                        <Edit3 className="h-3.5 w-3.5 mr-1.5 text-[#006c49]" />
                        Nhập thủ công
                      </Button>
                    </div>
                  </div>
                ) : null}
              </div>
            </Card>
          </div>

          <div className="flex flex-col gap-3 border-t border-slate-200 pt-4 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs text-slate-500">
              Bạn có thể lưu kết quả phân tích ngay sau khi tính toán hoàn tất (nhận xét AI hoặc thủ công là tùy chọn).
            </p>
            <Button
              onClick={handleSaveAnalysisResult}
              disabled={
                isSavingComment ||
                isSavingAnalysisResult ||
                isCalculationProcessing
              }
              className="shrink-0 bg-[#006c49] text-white shadow-xs hover:bg-[#00563a]"
            >
              {isSavingAnalysisResult ? (
                <>
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  Đang lưu kết quả...
                </>
              ) : (
                <>
                  <CheckCircle2 className="mr-2 h-4 w-4" />
                  Lưu kết quả phân tích
                </>
              )}
            </Button>
          </div>
        </div>
      )}

      {/* Modal Xác Nhận Xóa / Hủy Phiên Báo Cáo */}
      {showDeleteSessionModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs animate-in fade-in duration-150">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-slate-200 space-y-4">
            <div className="flex items-start justify-between">
              <div className="h-11 w-11 rounded-xl bg-rose-50 border border-rose-100 flex items-center justify-center text-rose-600 shrink-0">
                <AlertTriangle className="h-6 w-6" />
              </div>
              <button
                type="button"
                onClick={() => !isDeletingSession && setShowDeleteSessionModal(false)}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-lg"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="space-y-1.5">
              <h3 className="text-base font-bold text-slate-900">
                {statement?.isDraft
                  ? "Xác nhận hủy bản nháp phân tích"
                  : "Xác nhận xóa phiên báo cáo tài chính"}
              </h3>
              <p className="text-xs text-slate-500 leading-relaxed">
                {statement?.isDraft
                  ? "Bạn đang ở quy trình phân tích và chưa lưu báo cáo chính thức. Hủy bỏ sẽ dọn sạch tệp scan và dữ liệu bóc tách tạm thời của phiên này."
                  : "Báo cáo này đã được lưu chính thức. Thao tác xóa sẽ chuyển vào trạng thái lưu trữ bảo mật (xóa mềm), ẩn khỏi báo cáo và tổng quan Dashboard để bảo toàn lịch sử kiểm toán."}
              </p>
            </div>

            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1.5 text-slate-600">
              <div className="flex justify-between items-center">
                <span className="text-slate-400">Tệp tài liệu:</span>
                <span className="font-semibold text-slate-800 font-mono truncate max-w-[220px]" title={statement?.fileName}>
                  {statement?.fileName || `#${statementId}`}
                </span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-slate-400">Trạng thái:</span>
                <span className="font-semibold text-slate-800">
                  {statement?.isDraft ? "Bản nháp tạm (Chưa lưu)" : "Báo cáo chính thức"}
                </span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-slate-400">Kỳ BCTC:</span>
                <span className="font-semibold text-slate-800">
                  {currentPeriodText}
                </span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-slate-400">Mã phiên ID:</span>
                <span className="font-mono text-slate-600">
                  #{statementId}
                </span>
              </div>
            </div>

            {deleteSessionError && (
              <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-700 font-medium">
                {deleteSessionError}
              </div>
            )}

            <div className="flex items-center justify-end gap-2.5 pt-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setShowDeleteSessionModal(false)}
                disabled={isDeletingSession}
                className="text-xs h-9 px-4"
              >
                Hủy bỏ
              </Button>
              <Button
                size="sm"
                onClick={handleDeleteSession}
                disabled={isDeletingSession}
                className="bg-rose-600 hover:bg-rose-700 text-white font-semibold text-xs h-9 px-4 shadow-xs"
              >
                {isDeletingSession ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 mr-1.5 animate-spin" />
                    Đang xử lý...
                  </>
                ) : (
                  <>
                    <Trash2 className="h-3.5 w-3.5 mr-1.5" />
                    {statement?.isDraft ? "Hủy & Xóa bản nháp" : "Xác nhận xóa mềm"}
                  </>
                )}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

