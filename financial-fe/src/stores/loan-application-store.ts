import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { LoanApplication } from "@/features/loan-applications/types";

interface LoanApplicationState {
  loanApplications: LoanApplication[];
  activeLoanApplicationId: number | null;
  activeLoanApplication: LoanApplication | null;
  compareDrawerStatementId: number | null;
  setLoanApplications: (items: LoanApplication[]) => void;
  setActiveLoanApplicationId: (id: number | null) => void;
  setActiveLoanApplication: (app: LoanApplication | null) => void;
  openCompareDrawer: (statementId: number) => void;
  closeCompareDrawer: () => void;
  clear: () => void;
}

export const useLoanApplicationStore = create<LoanApplicationState>()(
  persist(
    (set, get) => ({
      loanApplications: [],
      activeLoanApplicationId: null,
      activeLoanApplication: null,
      compareDrawerStatementId: null,

      setLoanApplications: (items) => {
        const currentId = get().activeLoanApplicationId;
        const found = items.find((i) => i.id === currentId);
        const nextActive = found || (items.length > 0 ? items[0] : null);
        set({
          loanApplications: items,
          activeLoanApplication: nextActive,
          activeLoanApplicationId: nextActive ? nextActive.id : null,
        });
      },

      setActiveLoanApplicationId: (id) => {
        if (!id) {
          set({ activeLoanApplicationId: null, activeLoanApplication: null });
          return;
        }
        const found = get().loanApplications.find((i) => i.id === id) || null;
        set({
          activeLoanApplicationId: id,
          activeLoanApplication: found,
        });
      },

      setActiveLoanApplication: (app) => {
        set({
          activeLoanApplication: app,
          activeLoanApplicationId: app ? app.id : null,
        });
      },

      openCompareDrawer: (statementId) => set({ compareDrawerStatementId: statementId }),
      closeCompareDrawer: () => set({ compareDrawerStatementId: null }),

      clear: () =>
        set({
          loanApplications: [],
          activeLoanApplicationId: null,
          activeLoanApplication: null,
          compareDrawerStatementId: null,
        }),
    }),
    {
      name: "financial-loan-application-storage",
      partialize: (state) => ({
        activeLoanApplicationId: state.activeLoanApplicationId,
      }),
    }
  )
);
