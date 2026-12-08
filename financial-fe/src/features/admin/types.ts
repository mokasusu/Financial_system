import type { BillingSummary, UsageFeature } from "@/features/billing/types";
import type { UserRole, UserStatus } from "@/features/auth/types";

export type BillingCycle = "MONTHLY" | "YEARLY";

export interface AdminPlan {
  id: number;
  code: string;
  name: string;
  description?: string | null;
  price: number;
  billingCycle: BillingCycle;
  ocrQuota: number;
  aiQuota: number;
  exportQuota: number;
  active: boolean;
  sortOrder: number;
}

export interface PlanUpsertPayload {
  code?: string;
  name: string;
  description?: string;
  price: number;
  billingCycle: BillingCycle;
  ocrQuota: number;
  aiQuota: number;
  exportQuota: number;
  active: boolean;
  sortOrder: number;
}

export interface AdminCreditPack {
  id: number;
  code: string;
  name: string;
  feature: UsageFeature;
  quantity: number;
  price: number;
  active: boolean;
  sortOrder: number;
}

export interface CreditPackUpsertPayload {
  code?: string;
  name: string;
  feature: UsageFeature;
  quantity: number;
  price: number;
  active: boolean;
  sortOrder: number;
}

export interface AdminUser {
  id: number;
  fullName: string;
  email: string;
  phoneNumber?: string | null;
  role: UserRole;
  status: UserStatus;
  provider: string;
  createdAt?: string;
  billing: BillingSummary;
}

export interface AdminUsageLog {
  id: number;
  feature: UsageFeature;
  refId: number;
  source: "SUBSCRIPTION" | "TRIAL" | "PURCHASED" | "ADMIN";
  status: "RESERVED" | "COMMITTED" | "REFUNDED";
  createdAt: string;
}

export interface AdminUserDetail {
  user: AdminUser;
  recentUsage: AdminUsageLog[];
}

export interface AdminRevenueSummary {
  totalRevenue: number;
  planRevenue: number;
  creditRevenue: number;
  paidOrdersCount: number;
  activeSubscriptionsCount: number;
  totalUsersCount: number;
  payingUsersCount: number;
  conversionRatePercent: number;
  dailyRevenue: Array<{ date: string; revenue: number; orders: number }>;
  monthlyRevenue: Array<{ month: string; revenue: number; orders: number }>;
  byItem: Array<{
    itemCode: string;
    itemName: string;
    itemType: "PLAN" | "CREDIT";
    revenue: number;
    orders: number;
  }>;
  topUsers: Array<{
    userId: number;
    email: string;
    fullName: string;
    totalSpent: number;
    orders: number;
  }>;
  usageByFeature: Array<{ feature: UsageFeature; count: number }>;
}

export interface AdminOrder {
  id: number;
  userId: number;
  userEmail: string;
  userFullName: string;
  txnRef: string;
  itemType: "PLAN" | "CREDIT";
  itemCode: string;
  itemName: string;
  amount: number;
  status: "PENDING" | "PAID" | "FAILED" | "EXPIRED";
  provider: string;
  mock: boolean;
  paidAt?: string | null;
  createdAt: string;
}

export interface AdjustCreditsPayload {
  feature: UsageFeature;
  quantity: number;
  reason: string;
}