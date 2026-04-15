"use client";

import { create } from "zustand";
import { api } from "@/lib/api";
import type { Transaction, ConflictInfo, WSMessage } from "@/types";

interface TransactionState {
  // Data
  transactions: Map<string, Transaction>;
  total: number;
  page: number;
  pageSize: number;
  totalPages: number;
  isLoading: boolean;
  error: string | null;

  // Real-time conflict state
  editingUsers: Map<string, string>; // transactionId -> userId
  conflict: ConflictInfo | null;

  // Actions
  fetchTransactions: (params?: Record<string, string>) => Promise<void>;
  createTransaction: (data: import("@/types").TransactionCreate) => Promise<void>;
  updateTransaction: (
    id: string,
    data: import("@/types").TransactionUpdate
  ) => Promise<Transaction | null>;
  deleteTransaction: (id: string) => Promise<void>;
  updateMetadata: (id: string, fields: Record<string, unknown>) => Promise<void>;

  // Real-time handlers
  handleWSMessage: (message: WSMessage) => void;
  setConflict: (conflict: ConflictInfo | null) => void;
  clearError: () => void;
}

export const useTransactionStore = create<TransactionState>((set, get) => ({
  transactions: new Map(),
  total: 0,
  page: 1,
  pageSize: 20,
  totalPages: 0,
  isLoading: false,
  error: null,
  editingUsers: new Map(),
  conflict: null,

  fetchTransactions: async (params = {}) => {
    set({ isLoading: true, error: null });
    try {
      const result = await api.getTransactions(params);
      const map = new Map<string, Transaction>();
      result.items.forEach((t) => map.set(t.id, t));
      set({
        transactions: map,
        total: result.total,
        page: result.page,
        pageSize: result.page_size,
        totalPages: result.total_pages,
        isLoading: false,
      });
    } catch (e) {
      set({ error: (e as Error).message, isLoading: false });
    }
  },

  createTransaction: async (data) => {
    try {
      const txn = await api.createTransaction(data);
      set((state) => {
        const newMap = new Map(state.transactions);
        newMap.set(txn.id, txn);
        return { transactions: newMap, total: state.total + 1 };
      });
    } catch (e) {
      set({ error: (e as Error).message });
    }
  },

  updateTransaction: async (id, data) => {
    try {
      const updated = await api.updateTransaction(id, data);
      set((state) => {
        const newMap = new Map(state.transactions);
        newMap.set(updated.id, updated);
        return { transactions: newMap };
      });
      return updated;
    } catch (e: unknown) {
      const err = e as Error & { data?: { detail?: { server_version?: Transaction; your_version?: number; message?: string } } };
      if (err.message === "Conflict" && err.data?.detail) {
        // Optimistic lock conflict — show conflict resolution UI
        set({
          conflict: {
            transaction_id: id,
            server_version: err.data.detail.server_version as Transaction,
            local_changes: data,
          },
        });
        return null;
      }
      set({ error: err.message });
      return null;
    }
  },

  deleteTransaction: async (id) => {
    try {
      await api.deleteTransaction(id);
      set((state) => {
        const newMap = new Map(state.transactions);
        newMap.delete(id);
        return { transactions: newMap, total: state.total - 1 };
      });
    } catch (e) {
      set({ error: (e as Error).message });
    }
  },

  updateMetadata: async (id, fields) => {
    try {
      const updated = await api.updateMetadata(id, fields);
      set((state) => {
        const newMap = new Map(state.transactions);
        newMap.set(updated.id, updated);
        return { transactions: newMap };
      });
    } catch (e) {
      set({ error: (e as Error).message });
    }
  },

  handleWSMessage: (message: WSMessage) => {
    const { type, payload } = message;

    switch (type) {
      case "transaction_created": {
        const txn = payload as unknown as Transaction;
        set((state) => {
          const newMap = new Map(state.transactions);
          newMap.set(txn.id, txn);
          return { transactions: newMap, total: state.total + 1 };
        });
        break;
      }
      case "transaction_updated": {
        const txn = payload as unknown as Transaction;
        set((state) => {
          const newMap = new Map(state.transactions);
          newMap.set(txn.id, txn);
          return { transactions: newMap };
        });
        break;
      }
      case "transaction_deleted": {
        const { id } = payload as { id: string };
        set((state) => {
          const newMap = new Map(state.transactions);
          newMap.delete(id);
          return { transactions: newMap, total: state.total - 1 };
        });
        break;
      }
      case "edit_started": {
        const { transaction_id, user_id } = payload as {
          transaction_id: string;
          user_id: string;
        };
        set((state) => {
          const newMap = new Map(state.editingUsers);
          newMap.set(transaction_id, user_id);
          return { editingUsers: newMap };
        });
        break;
      }
      case "edit_ended": {
        const { transaction_id } = payload as { transaction_id: string };
        set((state) => {
          const newMap = new Map(state.editingUsers);
          newMap.delete(transaction_id);
          return { editingUsers: newMap };
        });
        break;
      }
    }
  },

  setConflict: (conflict) => set({ conflict }),
  clearError: () => set({ error: null }),
}));
