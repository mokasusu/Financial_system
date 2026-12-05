import type { FinancialStatement } from "./types";

type StatementStatusFields = Pick<
  FinancialStatement,
  "status" | "processingStatus"
>;

export function getStatementStatus(statement: StatementStatusFields) {
  return statement.processingStatus ?? statement.status;
}

export function isStatementConfirmed(statement: StatementStatusFields) {
  return getStatementStatus(statement) === "DATA_CONFIRMED";
}
