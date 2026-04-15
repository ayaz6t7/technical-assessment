"use client";

import { useState, useEffect } from "react";
import { wsManager } from "@/lib/websocket";
import { useTransactionStore } from "@/stores/transactionStore";
import { MetadataEditor } from "./MetadataEditor";
import type { Transaction, TransactionUpdate } from "@/types";

interface TransactionEditModalProps {
  transaction: Transaction | null;
  isCreating: boolean;
  onClose: () => void;
}

export function TransactionEditModal({
  transaction,
  isCreating,
  onClose,
}: TransactionEditModalProps) {
  const { createTransaction, updateTransaction, updateMetadata } =
    useTransactionStore();

  const [date, setDate] = useState("");
  const [amount, setAmount] = useState("");
  const [payee, setPayee] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    if (transaction) {
      setDate(transaction.date.slice(0, 16)); // datetime-local format
      setAmount(String(transaction.amount));
      setPayee(transaction.payee);
      setDescription(transaction.description);
      setCategory(transaction.category || "");

      // Notify other users we're editing
      wsManager.sendEditStarted(transaction.id);

      return () => {
        wsManager.sendEditEnded(transaction.id);
      };
    } else {
      setDate(new Date().toISOString().slice(0, 16));
      setAmount("");
      setPayee("");
      setDescription("");
      setCategory("");
    }
  }, [transaction]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);

    try {
      if (isCreating) {
        await createTransaction({
          date: new Date(date).toISOString(),
          amount: parseFloat(amount),
          payee,
          description,
          category: category || undefined,
        });
      } else if (transaction) {
        const update: TransactionUpdate = {
          version: transaction.version,
          date: new Date(date).toISOString(),
          amount: parseFloat(amount),
          payee,
          description,
          category: category || undefined,
        };
        await updateTransaction(transaction.id, update);
      }
      onClose();
    } catch {
      // Error is handled by the store
    } finally {
      setIsSaving(false);
    }
  };

  const handleMetadataSave = async (fields: Record<string, unknown>) => {
    if (transaction) {
      await updateMetadata(transaction.id, fields);
    }
  };

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50" role="dialog" aria-labelledby="modal-title" aria-modal="true">
      <div className="bg-white rounded-lg shadow-xl w-full max-w-lg mx-4 max-h-[90vh] overflow-y-auto">
        <div className="p-6">
          <div className="flex justify-between items-center mb-4">
            <h2 id="modal-title" className="text-xl font-semibold text-gray-900">
              {isCreating ? "New Transaction" : "Edit Transaction"}
            </h2>
            <button
              onClick={onClose}
              aria-label="Close modal"
              className="text-gray-400 hover:text-gray-600"
            >
              ✕
            </button>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Date
                </label>
                <input
                  type="datetime-local"
                  value={date}
                  onChange={(e) => setDate(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md text-gray-900"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Amount ($)
                </label>
                <input
                  type="number"
                  step="0.01"
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md text-gray-900"
                  required
                />
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Payee
              </label>
              <input
                type="text"
                value={payee}
                onChange={(e) => setPayee(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-md text-gray-900"
                required
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Description
              </label>
              <textarea
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-md text-gray-900"
                rows={2}
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Category (leave empty for auto-categorization)
              </label>
              <input
                type="text"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-md text-gray-900"
                placeholder="Auto-categorized if empty"
              />
            </div>

            {/* Dynamic Metadata Editor — only for existing transactions */}
            {!isCreating && transaction && (
              <div className="border-t pt-4 mt-4">
                <MetadataEditor
                  metadata={transaction.metadata}
                  onSave={handleMetadataSave}
                />
              </div>
            )}

            {/* Version info for existing transactions */}
            {!isCreating && transaction && (
              <p className="text-xs text-gray-400">
                Version: {transaction.version} | Last updated:{" "}
                {new Date(transaction.updated_at).toLocaleString()}
              </p>
            )}

            <div className="flex gap-3 pt-2">
              <button
                type="submit"
                disabled={isSaving}
                className="flex-1 bg-blue-600 text-white py-2 px-4 rounded-md hover:bg-blue-700 disabled:opacity-50"
              >
                {isSaving ? "Saving..." : isCreating ? "Create" : "Save Changes"}
              </button>
              <button
                type="button"
                onClick={onClose}
                className="flex-1 bg-gray-100 text-gray-700 py-2 px-4 rounded-md hover:bg-gray-200"
              >
                Cancel
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
