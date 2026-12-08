import type { UsageFeature } from "@/stores/quota-store";

export type { UsageFeature };

export interface SubscriptionInfo {
  id: number;
  planCode: string;
  planName: string;
  startAt: string;
  endAt: string;
  autoRenew: boolean;
}

export interface FeatureBalance {
  feature: UsageFeature;
  subscriptionLimit: number;
  subscriptionUsed: number;
  subscriptionRemaining: number;
  trialRemaining: number;
  purchasedRemaining: number;
  totalRemaining: number;
}

export interface BillingSummary {
  subscription: SubscriptionInfo | null;
  features: FeatureBalance[];
}

export interface Plan {
  id: number;
  code: string;
  name: string;
  description?: string;
  price: number;
  billingCycle: "MONTHLY" | "YEARLY";
  ocrQuota: number;
  aiQuota: number;
  exportQuota: number;
}

export interface CreditPack {
  id: number;
  code: string;
  name: string;
  feature: UsageFeature;
  quantity: number;
  price: number;
}

export interface PricingCatalog {
  plans: Plan[];
  creditPacks: CreditPack[];
}

export type OrderItemType = "PLAN" | "CREDIT";
export type PaymentOrderStatus = "PENDING" | "PAID" | "FAILED" | "EXPIRED";

export interface PaymentOrder {
  id: number;
  itemType: OrderItemType;
  itemId: number;
  itemCode: string;
  itemName: string;
  amount: number;
  status: PaymentOrderStatus;
  txnRef: string;
  provider: string;
  providerTxnNo?: string | null;
  mock: boolean;
  qrPayload?: string | null;
  qrImageUrl?: string | null;
  bankCode?: string | null;
  bankAccountNo?: string | null;
  bankAccountName?: string | null;
  expiresAt: string;
  paidAt?: string | null;
  createdAt: string;
}

export interface UserUsageLog {
  id: number;
  feature: UsageFeature;
  refId: number;
  source: "SUBSCRIPTION" | "TRIAL" | "PURCHASED" | "ADMIN";
  status: "RESERVED" | "COMMITTED" | "REFUNDED";
  createdAt: string;
}

export const FEATURE_LABELS: Record<UsageFeature, string> = {
  OCR: "OCR",
  AI: "Phân tích AI",
  EXPORT: "Xuất tờ trình",
};