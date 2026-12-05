export type EvaluationDirection = "HIGHER_IS_BETTER" | "LOWER_IS_BETTER";
export type FinancialRatioCategory = "LIQUIDITY" | "SOLVENCY" | "PROFITABILITY" | "EFFICIENCY";
export type FinancialUnit = "TIMES" | "PERCENT" | "DAYS" | "VND";

export interface IndustryGroup {
  id: number;
  groupCode: string;
  groupName: string;
  description?: string;
  isSystemDefault: boolean;
  isActive: boolean;
  thresholdCount: number;
  createdAt?: string;
  updatedAt?: string;
}

export interface IndustryThreshold {
  id: number;
  industryGroupId: number;
  industryGroupCode: string;
  industryGroupName: string;
  ratioCode: string;
  ratioName: string;
  category: FinancialRatioCategory;
  formulaExpression?: string;
  direction: EvaluationDirection;
  safeThreshold: number;
  warningThreshold: number;
  industryBenchmark: number;
  unit: FinancialUnit;
  isCoreKpi: boolean;
  isKeyRatio: boolean;
  description?: string;
  updatedAt?: string;
}

export interface IndustryGroupCreateRequest {
  groupCode: string;
  groupName: string;
  description?: string;
  baseGroupCode?: string;
}

export interface IndustryGroupUpdateRequest {
  groupName: string;
  description?: string;
  isActive?: boolean;
}

export interface ThresholdItemUpdate {
  ratioCode: string;
  safeThreshold: number;
  warningThreshold: number;
  industryBenchmark: number;
  direction?: EvaluationDirection;
  isKeyRatio?: boolean;
}
