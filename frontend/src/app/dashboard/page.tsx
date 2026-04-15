"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/stores/authStore";
import { useTransactionStore } from "@/stores/transactionStore";
import { wsManager } from "@/lib/websocket";
import { TransactionTable } from "./components/TransactionTable";
import { TransactionEditModal } from "./components/TransactionEditModal";
import { ConflictResolutionDialog } from "./components/ConflictResolutionDialog";
import type { Transaction, WSMessage } from "@/types";

export default function DashboardPage() {
  const router = useRouter();
  const { user, logout, initFromStorage } = useAuthStore();
  const fetchTransactions = useTransactionStore((s) => s.fetchTransactions);
  const deleteTransaction = useTransactionStore((s) => s.deleteTransaction);
  const conflict = useTransactionStore((s) => s.conflict);
  const error = useTransactionStore((s) => s.error);
  const total = useTransactionStore((s) => s.total);
  const clearError = useTransactionStore((s) => s.clearError);
  const handleWSMessage = useTransactionStore((s) => s.handleWSMessage);

  const [editingTransaction, setEditingTransaction] = useState<Transaction | null>(null);
  const [isCreating, setIsCreating] = useState(false);
  const [showModal, setShowModal] = useState(false);

  // Filters
  const [payeeFilter, setPayeeFilter] = useState("");
  const [metadataFilter, setMetadataFilter] = useState("");

  // Init auth from localStorage — run once on mount
  const initialized = useRef(false);
  useEffect(() => {
    if (!initialized.current) {
      initialized.current = true;
      initFromStorage();
    }
  }, [initFromStorage]);

  // Redirect if not authenticated
  useEffect(() => {
    const token = localStorage.getItem("token");
    if (!token) {
      router.push("/login");
    }
  }, [user, router]);

  // Fetch transactions on mount when user is available
  useEffect(() => {
    if (user) {
      fetchTransactions();
    }
  }, [user, fetchTransactions]);

  // Subscribe to WebSocket messages — use ref to avoid re-subscription
  const wsHandlerRef = useRef(handleWSMessage);
  wsHandlerRef.current = handleWSMessage;

  useEffect(() => {
    const unsubscribe = wsManager.subscribe((message: WSMessage) => {
      wsHandlerRef.current(message);
    });
    return unsubscribe;
  }, []);

  const handleEdit = useCallback((transaction: Transaction) => {
    setEditingTransaction(transaction);
    setIsCreating(false);
    setShowModal(true);
  }, []);

  const handleCreate = useCallback(() => {
    setEditingTransaction(null);
    setIsCreating(true);
    setShowModal(true);
  }, []);

  const handleDelete = useCallback(
    async (id: string) => {
      if (window.confirm("Are you sure you want to delete this transaction?")) {
        await deleteTransaction(id);
      }
    },
    [deleteTransaction]
  );

  const handleCloseModal = useCallback(() => {
    setShowModal(false);
    setEditingTransaction(null);
    setIsCreating(false);
  }, []);

  const handleSearch = useCallback(() => {
    const params: Record<string, string> = {};
    if (payeeFilter) params.payee = payeeFilter;
    if (metadataFilter) params.metadata_filter = metadataFilter;
    fetchTransactions(params);
  }, [payeeFilter, metadataFilter, fetchTransactions]);

  if (!user) return null;

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 py-4 flex justify-between items-center">
          <div>
            <h1 className="text-xl font-bold text-gray-900">
              Transaction Dashboard
            </h1>
            <p className="text-sm text-gray-500">
              {user.email} | {total} transactions
            </p>
          </div>
          <button
            onClick={logout}
            className="text-sm text-gray-500 hover:text-gray-700"
          >
            Sign Out
          </button>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 py-6">
        {/* Error banner */}
        {error && (
          <div
            role="alert"
            className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded mb-4 flex justify-between"
          >
            <span>{error}</span>
            <button
              onClick={clearError}
              aria-label="Dismiss error"
              className="text-red-500 hover:text-red-700"
            >
              ✕
            </button>
          </div>
        )}

        {/* Toolbar */}
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4 mb-4">
          <div className="flex flex-wrap gap-3 items-end">
            <div>
              <label htmlFor="payee-filter" className="block text-xs text-gray-500 mb-1">
                Payee
              </label>
              <input
                id="payee-filter"
                type="text"
                value={payeeFilter}
                onChange={(e) => setPayeeFilter(e.target.value)}
                placeholder="Search payee..."
                className="px-3 py-1.5 border border-gray-300 rounded text-sm text-gray-900"
              />
            </div>
            <div>
              <label htmlFor="metadata-filter" className="block text-xs text-gray-500 mb-1">
                Metadata (JSON)
              </label>
              <input
                id="metadata-filter"
                type="text"
                value={metadataFilter}
                onChange={(e) => setMetadataFilter(e.target.value)}
                placeholder='{"project_code":"P001"}'
                className="px-3 py-1.5 border border-gray-300 rounded text-sm font-mono text-gray-900"
              />
            </div>
            <button
              onClick={handleSearch}
              className="px-4 py-1.5 bg-gray-600 text-white rounded text-sm hover:bg-gray-700"
            >
              Search
            </button>
            <div className="flex-1" />
            <button
              onClick={handleCreate}
              className="px-4 py-1.5 bg-blue-600 text-white rounded text-sm hover:bg-blue-700"
            >
              + New Transaction
            </button>
          </div>
        </div>

        {/* Transaction Table */}
        <div className="bg-white rounded-lg shadow-sm border border-gray-200">
          <TransactionTable onEdit={handleEdit} onDelete={handleDelete} />
        </div>
      </main>

      {/* Edit/Create Modal */}
      {showModal && (
        <TransactionEditModal
          transaction={editingTransaction}
          isCreating={isCreating}
          onClose={handleCloseModal}
        />
      )}

      {/* Conflict Resolution Dialog */}
      {conflict && (
        <ConflictResolutionDialog
          serverVersion={conflict.server_version}
          localChanges={conflict.local_changes}
          transactionId={conflict.transaction_id}
          onResolved={handleCloseModal}
        />
      )}
    </div>
  );
}
