const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8001";

class ApiClient {
  private baseUrl: string;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl;
  }

  private getHeaders(): HeadersInit {
    const headers: HeadersInit = {
      "Content-Type": "application/json",
    };
    const token =
      typeof window !== "undefined" ? localStorage.getItem("token") : null;
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    return headers;
  }

  async request<T>(
    path: string,
    options: RequestInit = {}
  ): Promise<T> {
    const response = await fetch(`${this.baseUrl}${path}`, {
      ...options,
      headers: {
        ...this.getHeaders(),
        ...(options.headers || {}),
      },
    });

    if (response.status === 409) {
      const data = await response.json();
      const error = new Error("Conflict") as Error & { data: unknown };
      error.data = data;
      throw error;
    }

    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw new Error(data.detail || `HTTP ${response.status}`);
    }

    if (response.status === 204) {
      return undefined as T;
    }

    return response.json();
  }

  // Auth
  async register(email: string, password: string, orgName: string) {
    return this.request<{
      access_token: string;
      token_type: string;
      user: { id: string; email: string; org_id: string; role: string };
    }>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password, org_name: orgName }),
    });
  }

  async login(email: string, password: string) {
    return this.request<{
      access_token: string;
      token_type: string;
      user: { id: string; email: string; org_id: string; role: string };
    }>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  }

  // Transactions
  async getTransactions(params: Record<string, string> = {}) {
    const query = new URLSearchParams(params).toString();
    return this.request<{
      items: import("@/types").Transaction[];
      total: number;
      page: number;
      page_size: number;
      total_pages: number;
    }>(`/api/v1/transactions${query ? `?${query}` : ""}`);
  }

  async getTransaction(id: string) {
    return this.request<import("@/types").Transaction>(
      `/api/v1/transactions/${id}`
    );
  }

  async createTransaction(data: import("@/types").TransactionCreate) {
    return this.request<import("@/types").Transaction>(
      "/api/v1/transactions",
      {
        method: "POST",
        body: JSON.stringify(data),
      }
    );
  }

  async updateTransaction(id: string, data: import("@/types").TransactionUpdate) {
    return this.request<import("@/types").Transaction>(
      `/api/v1/transactions/${id}`,
      {
        method: "PUT",
        body: JSON.stringify(data),
      }
    );
  }

  async updateMetadata(id: string, fields: Record<string, unknown>) {
    return this.request<import("@/types").Transaction>(
      `/api/v1/transactions/${id}/metadata`,
      {
        method: "PATCH",
        body: JSON.stringify({ fields }),
      }
    );
  }

  async deleteTransaction(id: string) {
    return this.request<void>(`/api/v1/transactions/${id}`, {
      method: "DELETE",
    });
  }
}

export const api = new ApiClient(API_URL);
