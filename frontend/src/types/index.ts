export interface Organization {
  id: string;
  name: string;
  created_at: string;
}

export interface User {
  id: string;
  email: string;
  org_id: string;
  role: string;
  created_at: string;
}

export interface Transaction {
  id: string;
  org_id: string;
  date: string;
  amount: number;
  payee: string;
  description: string;
  category: string | null;
  metadata: Record<string, unknown>;
  version: number;
  created_by: string;
  updated_by: string | null;
  created_at: string;
  updated_at: string;
}

export interface TransactionCreate {
  date: string;
  amount: number;
  payee: string;
  description: string;
  category?: string;
  metadata?: Record<string, unknown>;
}

export interface TransactionUpdate {
  date?: string;
  amount?: number;
  payee?: string;
  description?: string;
  category?: string;
  metadata?: Record<string, unknown>;
  version: number; // Required for optimistic locking
}

export interface ConflictInfo {
  transaction_id: string;
  server_version: Transaction;
  local_changes: TransactionUpdate;
  conflicting_user?: string;
}

export interface AuthTokens {
  access_token: string;
  token_type: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  org_name: string;
}

// WebSocket message types
export type WSMessageType =
  | "transaction_created"
  | "transaction_updated"
  | "transaction_deleted"
  | "edit_started"
  | "edit_ended"
  | "conflict_alert";

export interface WSMessage {
  type: WSMessageType;
  payload: Record<string, unknown>;
  user_id: string;
  timestamp: string;
}

export interface AIValidationLog {
  id: string;
  transaction_id: string;
  ai_suggested_category: string;
  ai_confidence: number;
  ai_raw_response: string;
  validation_result: "accepted" | "rejected" | "corrected";
  rejection_reason: string | null;
  corrected_category: string | null;
  created_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}
