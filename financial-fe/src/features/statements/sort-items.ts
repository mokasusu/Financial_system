import type { StatementItem } from "@/features/statements/types";

const STATEMENT_TYPE_ORDER: Record<string, number> = {
  BALANCE_SHEET: 0,
  INCOME_STATEMENT: 1,
  CASH_FLOW: 2,
  CASH_FLOW_STATEMENT: 2,
};

const CODE_REGEX = /^\s*0*(\d+)([a-zA-Z]*)\s*$/;

function parseCodeOrder(code?: string | null): { num: number; suffix: string; raw: string } {
  const raw = (code ?? "").trim();
  if (!raw) {
    return { num: Number.MAX_SAFE_INTEGER, suffix: "", raw: "" };
  }
  const match = raw.match(CODE_REGEX);
  if (!match) {
    return { num: Number.MAX_SAFE_INTEGER, suffix: "", raw: raw.toLowerCase() };
  }
  return {
    num: Number.parseInt(match[1], 10),
    suffix: (match[2] ?? "").toLowerCase(),
    raw: raw.toLowerCase(),
  };
}

/**
 * Sắp xếp danh sách chỉ tiêu BCTC để các chỉ tiêu trong cùng một bảng luôn nằm liên tiếp nhau:
 * 1. Theo loại báo cáo: Bảng CĐKT -> Kết quả KD -> Lưu chuyển tiền tệ
 * 2. Theo mã số tăng dần tự nhiên: 01, 02, 10, ..., 100, 110, 111, ..., 411, 411a, 411b, ..., 440
 * 3. Các dòng không có mã số xếp cuối cùng trong đúng nhóm báo cáo của chúng (ổn định theo id)
 */
export function sortStatementItems<T extends Pick<StatementItem, "id" | "statementType" | "code">>(
  items: readonly T[]
): T[] {
  return [...items].sort((a, b) => {
    const typeA = STATEMENT_TYPE_ORDER[a.statementType ?? ""] ?? 99;
    const typeB = STATEMENT_TYPE_ORDER[b.statementType ?? ""] ?? 99;
    if (typeA !== typeB) return typeA - typeB;

    const codeA = parseCodeOrder(a.code);
    const codeB = parseCodeOrder(b.code);
    if (codeA.num !== codeB.num) return codeA.num - codeB.num;
    if (codeA.suffix !== codeB.suffix) return codeA.suffix.localeCompare(codeB.suffix);
    if (codeA.raw !== codeB.raw) return codeA.raw.localeCompare(codeB.raw);

    return (a.id ?? 0) - (b.id ?? 0);
  });
}
