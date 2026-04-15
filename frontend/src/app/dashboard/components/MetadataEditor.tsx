"use client";

import { useState } from "react";

interface MetadataEditorProps {
  metadata: Record<string, unknown>;
  onSave: (fields: Record<string, unknown>) => void;
  disabled?: boolean;
}

export function MetadataEditor({ metadata, onSave, disabled }: MetadataEditorProps) {
  const [newKey, setNewKey] = useState("");
  const [newValue, setNewValue] = useState("");

  const entries = Object.entries(metadata);

  const handleAdd = () => {
    if (newKey.trim() && newValue.trim()) {
      onSave({ [newKey.trim()]: newValue.trim() });
      setNewKey("");
      setNewValue("");
    }
  };

  const handleRemove = (key: string) => {
    // Set to null to remove the key
    onSave({ [key]: null });
  };

  return (
    <div className="space-y-2">
      <h4 className="text-sm font-medium text-gray-700">Dynamic Metadata</h4>

      {entries.length > 0 ? (
        <div className="space-y-1">
          {entries.map(([key, value]) => (
            <div key={key} className="flex items-center gap-2 text-sm">
              <span className="font-mono bg-gray-100 px-2 py-0.5 rounded text-gray-700">
                {key}
              </span>
              <span className="text-gray-500">=</span>
              <span className="text-gray-800">{String(value)}</span>
              {!disabled && (
                <button
                  onClick={() => handleRemove(key)}
                  className="text-red-400 hover:text-red-600 text-xs"
                >
                  remove
                </button>
              )}
            </div>
          ))}
        </div>
      ) : (
        <p className="text-sm text-gray-400 italic">No metadata</p>
      )}

      {!disabled && (
        <div className="flex gap-2 mt-2">
          <input
            type="text"
            placeholder="Key"
            value={newKey}
            onChange={(e) => setNewKey(e.target.value)}
            className="flex-1 px-2 py-1 border border-gray-300 rounded text-sm text-gray-900"
          />
          <input
            type="text"
            placeholder="Value"
            value={newValue}
            onChange={(e) => setNewValue(e.target.value)}
            className="flex-1 px-2 py-1 border border-gray-300 rounded text-sm text-gray-900"
          />
          <button
            onClick={handleAdd}
            className="px-3 py-1 bg-gray-600 text-white rounded text-sm hover:bg-gray-700"
          >
            Add
          </button>
        </div>
      )}
    </div>
  );
}
