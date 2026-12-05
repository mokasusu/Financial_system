export { cn } from "cn"

const financialAmountFormatter = new Intl.NumberFormat("en-US");

export function formatFinancialAmount(
  value: number | string | null | undefined
): string {
  if (value === null || value === undefined || value === "") {
    return "";
  }

  const amount =
    typeof value === "number" ? value : Number(value.replace(/,/g, ""));
  return Number.isFinite(amount)
    ? financialAmountFormatter.format(amount)
    : String(value);
}
