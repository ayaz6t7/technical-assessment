"use client";

import { useMemo } from "react";
import { useTransactionStore } from "@/stores/transactionStore";
import { CategoryBadge } from "./CategoryBadge";
import { ConflictBanner } from "./ConflictBanner";
import type { Transaction } from "@/types";

interface TransactionTableProps {
  onEdit: (transaction: Transaction) => void;
  onDelete: (id: string) => void;
}

export function TransactionTable({ onEdit, onDelete }: TransactionTableProps) {
  const transactions = useTransactionStore((s) => s.transactions);
  const editingUsers = useTransactionStore((s) => s.editingUsers);
  const isLoading = useTransactionStore((s) => s.isLoading);

  // Convert Map to sorted array — memoized to avoid re-renders
  const sortedTransactions = useMemo(() => {
    return Array.from(transactions.values()).sort(
      (a, b) => new Date(b.date).getTime() - new Date(a.date).getTime()
    );
  }, [transactions]);

  if (isLoading) {
    return (
      <div className="flex justify-center py-12">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600" />
      </div>
    );
  }

  if (sortedTransactions.length === 0) {
    return (
      <div className="text-center py-12 text-gray-500">
        No transactions yet. Create your first transaction to get started.
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse">
        <thead>
          <tr className="border-b border-gray-200 text-left">
            <th scope="col" className="py-3 px-4 text-sm font-medium text-gray-500">Date</th>
            <th scope="col" className="py-3 px-4 text-sm font-medium text-gray-500">Payee</th>
            <th scope="col" className="py-3 px-4 text-sm font-medium text-gray-500">Description</th>
            <th scope="col" className="py-3 px-4 text-sm font-medium text-gray-500 text-right">Amount</th>
            <th scope="col" className="py-3 px-4 text-sm font-medium text-gray-500">Category</th>
            <th scope="col" className="py-3 px-4 text-sm font-medium text-gray-500">Metadata</th>
            <th scope="col" className="py-3 px-4 text-sm font-medium text-gray-500">Status</th>
            <th scope="col" className="py-3 px-4 text-sm font-medium text-gray-500">Actions</th>
          </tr>
        </thead>
        <tbody>
          {sortedTransactions.map((txn) => {
            const editingUser = editingUsers.get(txn.id);
            const metadataKeys = Object.keys(txn.metadata || {});

            return (
              <tr
                key={txn.id}
                className={`border-b border-gray-100 hover:bg-gray-50 transition-colors ${
                  editingUser ? "bg-yellow-50" : ""
                }`}
              >
                <td className="py-3 px-4 text-sm text-gray-700">
                  {new Date(txn.date).toLocaleDateString()}
                </td>
                <td className="py-3 px-4 text-sm font-medium text-gray-900">
                  {txn.payee}
                </td>
                <td className="py-3 px-4 text-sm text-gray-600 max-w-xs truncate">
                  {txn.description}
                </td>
                <td className="py-3 px-4 text-sm text-gray-900 text-right font-mono">
                  ${Number(txn.amount).toLocaleString("en-US", {
                    minimumFractionDigits: 2,
                  })}
                </td>
                <td className="py-3 px-4">
                  <CategoryBadge category={txn.category} />
                </td>
                <td className="py-3 px-4">
                  {metadataKeys.length > 0 ? (
                    <div className="flex flex-wrap gap-1">
                      {metadataKeys.map((key) => (
                        <span
                          key={key}
                          className="inline-block bg-gray-100 text-gray-600 text-xs px-1.5 py-0.5 rounded font-mono"
                        >
                          {key}
                        </span>
                      ))}
                    </div>
                  ) : (
                    <span className="text-xs text-gray-400">—</span>
                  )}
                </td>
                <td className="py-3 px-4">
                  {editingUser && (
                    <ConflictBanner
                      editingUserId={editingUser}
                      transactionId={txn.id}
                    />
                  )}
                  <span className="text-xs text-gray-400">v{txn.version}</span>
                </td>
                <td className="py-3 px-4">
                  <div className="flex gap-2">
                    <button
                      onClick={() => onEdit(txn)}
                      className="text-sm text-blue-600 hover:text-blue-800"
                    >
                      Edit
                    </button>
                    <button
                      onClick={() => onDelete(txn.id)}
                      className="text-sm text-red-500 hover:text-red-700"
                    >
                      Delete
                    </button>
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
