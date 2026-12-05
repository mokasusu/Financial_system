import type { FinancialStatement } from "@/features/statements/types";

export type LoanWorkflowStatus = "DRAFT" | "ANALYZING" | "READY_FOR_PROPOSAL";

export type CompanyLegalType =
  | "JOINT_STOCK_COMPANY"
  | "SINGLE_MEMBER_LIMITED_LIABILITY_COMPANY"
  | "MULTI_MEMBER_LIMITED_LIABILITY_COMPANY"
  | "PARTNERSHIP_COMPANY"
  | "PRIVATE_ENTERPRISE"
  | "OTHER";

export interface LoanApplication {
  id: number;
  applicationCode: string;
  industryGroupId: number;
  industryGroupCode: string;
  industryGroupName: string;
  companyName: string;
  taxCode?: string | null;
  companyType?: CompanyLegalType | null;
  businessDetail?: string | null;
  establishedDate?: string | null;
  legalRepresentative?: string | null;
  address?: string | null;
  phone?: string | null;
  email?: string | null;
  website?: string | null;
  loanPurpose?: string | null;
  requestedAmount?: number | null;
  loanTermMonths?: number | null;
  borrowingMethod?: string | null;
  repaymentMethod?: string | null;
  collateralInfo?: string | null;
  analystNotes?: string | null;
  workflowStatus: LoanWorkflowStatus;
  workflowStatusDisplay?: string;
  totalStatements: number;
  confirmedStatements: number;
  createdAt: string;
  updatedAt: string;
  statements?: FinancialStatement[];
}

export interface LoanApplicationRequest {
  companyName: string;
  taxCode?: string;
  industryGroupId: number;
  companyType?: CompanyLegalType;
  businessDetail?: string;
  establishedDate?: string;
  legalRepresentative?: string;
  address?: string;
  phone?: string;
  email?: string;
  website?: string;
  loanPurpose?: string;
  requestedAmount?: number;
  loanTermMonths?: number;
  borrowingMethod?: string;
  repaymentMethod?: string;
  collateralInfo?: string;
  analystNotes?: string;
}

export interface TaxCodeLookupResponse {
  found: boolean;
  taxCode?: string;
  companyName?: string;
  industryGroupId?: number;
  industryGroupName?: string;
  companyType?: CompanyLegalType;
  businessDetail?: string;
  establishedDate?: string;
  legalRepresentative?: string;
  address?: string;
  phone?: string;
  email?: string;
  website?: string;
}

// --- 9-Section Credit Proposal Report DTO ---
export interface CreditProposalReport {
  loanApplicationId: number;
  applicationCode: string;
  generatedAt: string;
  activeStatementId: number;
  generalCompanyInfo: {
    companyName: string;
    taxCode: string;
    industryGroupName: string;
    businessDetail: string;
    companyTypeDisplay: string;
    legalRepresentative: string;
    establishedDateDisplay: string;
    address: string;
    contactInfo: string;
    analyzedPeriodsSummary: string;
    accountingStandard: string;
    currencyUnit: string;
  };
  creditRequestInfo: {
    loanPurpose: string;
    requestedAmount?: number | null;
    requestedAmountDisplay: string;
    loanTermMonths?: number | null;
    loanTermDisplay: string;
    borrowingMethod: string;
    repaymentMethod: string;
    collateralInfo: string;
  };
  financialConditionAnalysis: {
    multiStatementMode: boolean;
    periodColumns: string[];
    balanceSheetItems: StatementLineAnalysis[];
    incomeStatementItems: StatementLineAnalysis[];
    cashFlowStatementItems: StatementLineAnalysis[];
    capitalAndAssetChart: {
      totalAssets?: number | null;
      currentAssets?: number | null;
      nonCurrentAssets?: number | null;
      totalLiabilities?: number | null;
      currentLiabilities?: number | null;
      equity?: number | null;
      netRevenue?: number | null;
      grossProfit?: number | null;
      netProfit?: number | null;
      debtPercent?: number | null;
      equityPercent?: number | null;
      currentAssetsPercent?: number | null;
    };
    assetAndCapitalObservations: string[];
    revenueAndProfitObservations: string[];
    cashFlowAndTrendObservations: string[];
  };
  financialRatioGroups: {
    groupCode: string;
    groupName: string;
    ratios: {
      ratioCode: string;
      ratioName: string;
      formulaDisplay: string;
      calculatedValue?: number | null;
      normalizedValue?: number | null;
      formattedValue: string;
      unitDisplay: string;
      safeThreshold?: number | null;
      warningThreshold?: number | null;
      industryBenchmark?: number | null;
      direction: string;
      isKeyRatio?: boolean;
      bandStatus: string;
      bandLabel: string;
      commentary: string;
    }[];
  }[];
  repaymentCapacityAssessment: {
    operatingCashFlow?: number | null;
    operatingCashFlowDisplay: string;
    netProfitAfterTax?: number | null;
    netProfitDisplay: string;
    cashAndEquivalents?: number | null;
    currentLiabilities?: number | null;
    equity?: number | null;
    ocfToCurrentLiabilities?: number | null;
    requestedLoanToEquityPercent?: number | null;
    requestedLoanToAssetsPercent?: number | null;
    cashFlowGenerationComment: string;
    shortTermObligationComment: string;
    debtServiceCoverageComment: string;
  };
  financialRiskAssessment: {
    overallRiskLevel: string;
    totalIdentifiedRisks: number;
    highOrCriticalCount: number;
    mediumCount: number;
    lowCount: number;
    accountingValidationPassed: number;
    accountingValidationTotal: number;
    riskItems: {
      riskAspect: string;
      title: string;
      severityCode: string;
      severityLabel: string;
      basisAndEvidence: string;
      controlMeasure: string;
    }[];
  };
  appraisalConclusion: {
    overallHealthScore?: number | null;
    healthClassificationDisplay: string;
    executiveSummary: string;
    strengths: string[];
    limitationsAndWeaknesses: string[];
    earlyWarningSignals: string[];
    creditConsiderations: string[];
  };
  creditProposal: {
    systemRecommendations: string[];
    analystCommentary: string;
    suggestedControlConditions: string[];
    decisionSupportDisclaimer: string;
  };
  signatureBlock: {
    reportDateDisplay: string;
    preparedByTitle: string;
    preparedByName: string;
    reviewerTitle: string;
    approverTitle: string;
  };
}

export interface StatementLineAnalysis {
  code: string;
  key?: string | null;
  label: string;
  periodValues: Record<string, number | null>;
  baseValue?: number | null;
  latestValue?: number | null;
  absoluteChange?: number | null;
  percentageChange?: number | null;
  structureProportionPercent?: number | null;
  fluctuationText: string;
}
