import type { FinancialStatement } from "@/features/statements/types";

export function getPeriodInfo(
  statement: Pick<
    FinancialStatement,
    "currentPeriodLabel" | "period" | "fiscalYear" | "id"
  >
) {
  const rawPeriod = statement.period || statement.currentPeriodLabel || "";
  const combinedPeriodText = [statement.period, statement.currentPeriodLabel]
    .filter(Boolean)
    .join(" ")
    .trim();
  const periodText = rawPeriod.trim();
  const quarterMatch =
    combinedPeriodText.match(/(?:Q|QUÝ)\s*(IV|III|II|I|[1-4])\s*[/-]?\s*(20\d{2})/i) ||
    combinedPeriodText.match(/(20\d{2})\s*[/-]?\s*(?:Q|QUÝ)\s*(IV|III|II|I|[1-4])/i);

  if (quarterMatch) {
    const year = /^\d{4}$/.test(quarterMatch[1])
      ? quarterMatch[1]
      : quarterMatch[2];
    const quarterToken = /^\d{4}$/.test(quarterMatch[1])
      ? quarterMatch[2]
      : quarterMatch[1];
    const quarterMap: Record<string, string> = {
      I: "1",
      II: "2",
      III: "3",
      IV: "4",
    };
    const quarter = quarterMap[quarterToken.toUpperCase()] || quarterToken;
    return {
      kind: "quarter" as const,
      key: `${year}-Q${quarter}`,
      label: `Q${quarter}/${year}`,
      sort: Number(year) * 10 + Number(quarter),
    };
  }

  const year =
    statement.fiscalYear?.toString() ||
    periodText.match(/20\d{2}/)?.[0] ||
    "";
  if (year) {
    return {
      kind: "annual" as const,
      key: `FY${year}`,
      label: `FY${year}`,
      sort: Number(year) * 10,
    };
  }

  return {
    kind: "other" as const,
    key: periodText || `statement-${statement.id}`,
    label: periodText || "Chưa xác định kỳ",
    sort: 0,
  };
}
