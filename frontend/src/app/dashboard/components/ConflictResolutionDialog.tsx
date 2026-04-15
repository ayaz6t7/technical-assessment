"use client";

import { useState } from "react";
import { useTransactionStore } from "@/stores/transactionStore";
import type { Transaction, TransactionUpdate } from "@/types";

interface ConflictResolutionDialogProps {
  serverVersion: Transaction;
  localChanges: TransactionUpdate;
  transactionId: string;
  onResolved: () => void;
}

export function ConflictResolutionDialog({
  serverVersion,
  localChanges,
  transactionId,
  onResolved,
}: ConflictResolutionDialogProps) {
  const updateTransaction = useTransactionStore((s) => s.updateTransaction);
  const setConflict = useTransactionStore((s) => s.setConflict);
  const [isApplying, setIsApplying] = useState(false);

  const handleAcceptServer = () => {
    setConflict(null);
    onResolved();
  };

  const handleForceMine = async () => {
    setIsApplying(true);
    try {
      const update: TransactionUpdate = {
        ...localChanges,
        version: serverVersion.version,
      };
      const result = await updateTransaction(transactionId, update);
      if (result !== null) {
        // Success — close dialog
        setConflict(null);
        onResolved();
      }
      // If null, a new conflict was detected — dialog will re-render with new data
    } finally {
      setIsApplying(false);
    }
  };

  const handleCancel = () => {
    setConflict(null);
    onResolved();
  };

  return (
    <div
      className="fixed inset-0 bg-black/60 flex items-center justify-center z-50"
      role="dialog"
      aria-labelledby="conflict-title"
      aria-modal="true"
    >
      <div className="bg-white rounded-lg shadow-xl w-full max-w-2xl mx-4">
        <div className="p-6">
          <h2 id="conflict-title" className="text-xl font-semibold text-red-600 mb-4">
            Conflict Detected
          </h2>
          <p className="text-gray-600 mb-6">
            Another user modified this transaction while you were editing.
            Choose how to resolve:
          </p>

          <div className="grid grid-cols-2 gap-6 mb-6">
            {/* Server Version */}
            <div className="border rounded-lg p-4 bg-green-50">
              <h3 className="font-medium text-green-800 mb-3">
                Server Version (Current)
              </h3>
              <div className="space-y-2 text-sm">
                <div>
                  <span className="text-gray-500">Amount:</span>{" "}
                  <span className="text-gray-900">${String(serverVersion.amount)}</span>
                </div>
                <div>
                  <span className="text-gray-500">Payee:</span>{" "}
                  <span className="text-gray-900">{serverVersion.payee}</span>
                </div>
                <div>
                  <span className="text-gray-500">Description:</span>{" "}
                  <span className="text-gray-900">{serverVersion.description}</span>
                </div>
                <div>
                  <span className="text-gray-500">Category:</span>{" "}
                  <span className="text-gray-900">{serverVersion.category || "—"}</span>
                </div>
                <div className="text-xs text-gray-400">
                  Version: {serverVersion.version}
                </div>
              </div>
            </div>

            {/* Local Changes */}
            <div className="border rounded-lg p-4 bg-blue-50">
              <h3 className="font-medium text-blue-800 mb-3">
                Your Changes
              </h3>
              <div className="space-y-2 text-sm">
                {localChanges.amount !== undefined && (
                  <div>
                    <span className="text-gray-500">Amount:</span>{" "}
                    <span className="font-medium text-blue-900">
                      ${String(localChanges.amount)}
                    </span>
                  </div>
                )}
                {localChanges.payee !== undefined && (
                  <div>
                    <span className="text-gray-500">Payee:</span>{" "}
                    <span className="font-medium text-blue-900">
                      {localChanges.payee}
                    </span>
                  </div>
                )}
                {localChanges.description !== undefined && (
                  <div>
                    <span className="text-gray-500">Description:</span>{" "}
                    <span className="font-medium text-blue-900">
                      {localChanges.description}
                    </span>
                  </div>
                )}
                {localChanges.category !== undefined && (
                  <div>
                    <span className="text-gray-500">Category:</span>{" "}
                    <span className="font-medium text-blue-900">
                      {localChanges.category || "—"}
                    </span>
                  </div>
                )}
                <div className="text-xs text-gray-400">
                  Based on version: {localChanges.version}
                </div>
              </div>
            </div>
          </div>

          <div className="flex gap-3">
            <button
              onClick={handleAcceptServer}
              disabled={isApplying}
              className="flex-1 bg-green-600 text-white py-2 px-4 rounded-md hover:bg-green-700 disabled:opacity-50"
            >
              Accept Server Version
            </button>
            <button
              onClick={handleForceMine}
              disabled={isApplying}
              className="flex-1 bg-blue-600 text-white py-2 px-4 rounded-md hover:bg-blue-700 disabled:opacity-50"
            >
              {isApplying ? "Applying..." : "Apply My Changes"}
            </button>
            <button
              onClick={handleCancel}
              disabled={isApplying}
              className="bg-gray-100 text-gray-700 py-2 px-4 rounded-md hover:bg-gray-200 disabled:opacity-50"
            >
              Cancel
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
