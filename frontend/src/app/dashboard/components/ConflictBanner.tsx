"use client";

interface ConflictBannerProps {
  editingUserId: string;
  transactionId: string;
}

export function ConflictBanner({ editingUserId }: ConflictBannerProps) {
  return (
    <div className="bg-yellow-50 border border-yellow-200 text-yellow-800 text-xs px-2 py-1 rounded flex items-center gap-1">
      <span className="inline-block w-2 h-2 bg-yellow-400 rounded-full animate-pulse" />
      User {editingUserId.slice(0, 8)}... is editing
    </div>
  );
}
