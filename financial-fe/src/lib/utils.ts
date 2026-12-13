export { cn } from "cn"

const financialAmountFormatter = new Intl.NumberFormat("en-US", {
  maximumFractionDigits: 4,
});

const MAX_SAFE_FINANCIAL_AMOUNT = 999_999_999_999_999;

export interface ParsedFinancialAmount {
  valid: boolean;
  value: number | null;
  formatted: string;
  isIntermediate?: boolean;
  error?: string;
}

export function formatFinancialAmount(
  value: number | string | null | undefined
): string {
  if (value === null || value === undefined || value === "") {
    return "";
  }
  if (typeof value === "string") {
    const trimmed = value.trim();
    if (trimmed === "" || trimmed === "-") {
      return trimmed;
    }
    const parsed = parseFinancialAmountInput(trimmed);
    if (parsed.valid && parsed.value !== null) {
      return financialAmountFormatter.format(parsed.value);
    }
    return value;
  }

  return Number.isFinite(value)
    ? financialAmountFormatter.format(value)
    : String(value);
}

const dotCountOf = (s: string) => (s.match(/\./g) || []).length;

/**
 * Parses & validates a user-entered or pasted financial number supporting both
 * Vietnamese dot separators (1.234.567 / 1.234,56) and US comma separators (1,234,567 / 1,234.56),
 * as well as negative signs (-1.000.000) and accounting parentheses ((1.000.000)).
 */
export function parseFinancialAmountInput(
  raw: string,
  options?: { allowNegative?: boolean; maxAbs?: number }
): ParsedFinancialAmount {
  const allowNegative = options?.allowNegative ?? true;
  const maxAbs = options?.maxAbs ?? MAX_SAFE_FINANCIAL_AMOUNT;
  const trimmed = raw.trim();

  if (trimmed === "") {
    return { valid: true, value: null, formatted: "" };
  }
  if (trimmed === "-") {
    if (!allowNegative) {
      return {
        valid: false,
        value: null,
        formatted: trimmed,
        error: "Số tiền không được âm",
      };
    }
    return { valid: true, value: null, formatted: "-", isIntermediate: true };
  }

  // Allow accounting parentheses (e.g. "(1.000.000)") only when balanced
  let isNegative = false;
  let body = trimmed.replace(/\s+/g, "");
  if (body.startsWith("(") && body.endsWith(")") && body.length > 2) {
    isNegative = true;
    body = body.slice(1, -1);
  } else if (body.startsWith("-")) {
    isNegative = true;
    body = body.slice(1);
  }

  if (isNegative && !allowNegative) {
    return {
      valid: false,
      value: null,
      formatted: raw,
      error: "Số tiền không được âm",
    };
  }

  // Only digits, dots, and commas are permitted in the numeric body
  if (!/^[\d.,]+$/.test(body) || !/\d/.test(body)) {
    return {
      valid: false,
      value: null,
      formatted: raw,
      error: "Chỉ nhập số, dấu âm (-) và dấu phân cách (. hoặc ,)",
    };
  }

  // Handle trailing decimal dot while typing (e.g. "1,000.")
  if (body.endsWith(".") && dotCountOf(body) === 1 && body.length > 1) {
    const withoutTrail = body.slice(0, -1).replace(/,/g, "");
    if (/^\d+$/.test(withoutTrail)) {
      const intNum = Number(withoutTrail);
      if (Number.isFinite(intNum) && intNum <= maxAbs) {
        const prefix = isNegative ? "-" : "";
        return {
          valid: true,
          value: isNegative ? -intNum : intNum,
          formatted: `${prefix}${financialAmountFormatter.format(intNum)}.`,
          isIntermediate: true,
        };
      }
    }
  }

  const dotCount = dotCountOf(body);
  const commaCount = (body.match(/,/g) || []).length;
  let normalized: string;

  if (dotCount > 0 && commaCount > 0) {
    // Mixed separators: whichever appears last is the decimal separator
    const lastDot = body.lastIndexOf(".");
    const lastComma = body.lastIndexOf(",");
    if (lastDot > lastComma) {
      normalized = body.replace(/,/g, "");
    } else {
      normalized = body.replace(/\./g, "").replace(",", ".");
    }
  } else if (commaCount > 0) {
    // Commas are live thousand separators (e.g. typing "1,234" + "5" -> "1,2345" -> 12,345,
    // or backspace "1,234" -> "1,23" -> 123). Strip commas cleanly.
    normalized = body.replace(/,/g, "");
  } else if (dotCount > 1) {
    // Multiple dots -> Vietnamese thousand separators (e.g. pasted "356.691.280.424")
    normalized = body.replace(/\./g, "");
  } else if (dotCount === 1) {
    const [intPart, fracPart] = body.split(".");
    // Single dot with 3 trailing digits and non-zero integer part -> Vietnamese thousands (e.g. "500.000")
    if (fracPart.length === 3 && intPart.length >= 1 && intPart !== "0") {
      normalized = intPart + fracPart;
    } else {
      normalized = `${intPart}.${fracPart}`;
    }
  } else {
    normalized = body;
  }

  const parsedNum = Number(normalized);
  if (!Number.isFinite(parsedNum)) {
    return {
      valid: false,
      value: null,
      formatted: raw,
      error: "Định dạng số tiền không hợp lệ",
    };
  }

  if (Math.abs(parsedNum) > maxAbs) {
    return {
      valid: false,
      value: null,
      formatted: raw,
      error: "Giá trị vượt quá giới hạn cho phép",
    };
  }

  const signedVal = isNegative && parsedNum !== 0 ? -parsedNum : parsedNum;
  return {
    valid: true,
    value: signedVal,
    formatted: financialAmountFormatter.format(signedVal),
  };
}
