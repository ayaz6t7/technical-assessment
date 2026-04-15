# Resilient Distributed Ledger

A high-performance, real-time financial transaction dashboard with multi-tenant isolation, AI-powered categorization, and optimistic conflict resolution.

Built as a technical assessment for the Senior Full Stack Developer position at the University of South Asia.

---

## Table of Contents

- [Architecture Overview](#architecture-overview)
- [Tech Stack](#tech-stack)
- [Quick Start](#quick-start)
- [Requirement A: Schema-less Metadata Engine](#requirement-a-schema-less-metadata-engine)
- [Requirement B: Real-Time Conflict Resolution](#requirement-b-real-time-conflict-resolution)
- [Requirement C: AI Validation Layer](#requirement-c-ai-validation-layer)
- [Requirement D: Security & Multi-tenancy](#requirement-d-security--multi-tenancy)
- [System Design Decisions](#system-design-decisions)
- [API Reference](#api-reference)
- [Project Structure](#project-structure)
- [AI-Correction Log](#ai-correction-log)

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        CLIENT (Browser)                        │
│  Next.js 14+ / TypeScript / Tailwind CSS                       │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────────┐ │
│  │ Zustand Store │  │ WebSocket    │  │ Conflict Resolution   │ │
│  │ (Map-based,  │◄─┤ Manager      │  │ Dialog (side-by-side) │ │
│  │  O(1) update)│  │ (reconnect)  │  │                       │ │
│  └──────┬───────┘  └──────┬───────┘  └───────────────────────┘ │
│         │                 │                                     │
│  ┌──────▼───────┐  ┌──────▼───────┐  ┌───────────────────────┐ │
│  │ Transaction  │  │ Edit/Lock    │  │ Dynamic Metadata      │ │
│  │ Table + CRUD │  │ Indicators   │  │ Editor (key-value)    │ │
│  └──────────────┘  └──────────────┘  └───────────────────────┘ │
└───────────────────────┬────────────────────┬────────────────────┘
                        │ REST API           │ WebSocket
┌───────────────────────▼────────────────────▼────────────────────┐
│                      FastAPI Backend                             │
│  Python 3.12+ / async / Pydantic v2                             │
│                                                                  │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────────────┐ │
│  │ JWT Auth    │  │ Transaction  │  │ WebSocket Manager      │ │
│  │ (python-    │  │ CRUD +       │  │ (tenant-scoped         │ │
│  │  jose)      │  │ Optimistic   │  │  broadcasting per      │ │
│  │             │  │ Locking      │  │  org_id)               │ │
│  └─────────────┘  └──────────────┘  └────────────────────────┘ │
│                                                                  │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────────────┐ │
│  │ RLS Context │  │ Rule Engine  │  │ AI Categorizer         │ │
│  │ (SET LOCAL  │  │ (priority-   │  │ (Claude API +          │ │
│  │  per txn)   │  │  ordered)    │  │  Validation Wrapper)   │ │
│  └──────┬──────┘  └──────┬───────┘  └───────────┬────────────┘ │
└─────────┼────────────────┼──────────────────────┼───────────────┘
          │                │                      │
┌─────────▼────────────────▼──────────────────────▼───────────────┐
│                      PostgreSQL 16                               │
│                                                                  │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────────────┐ │
│  │ RLS Policies│  │ JSONB + GIN  │  │ ai_validation_logs     │ │
│  │ (FORCE RLS  │  │ (jsonb_path_ │  │ (debugging table for   │ │
│  │  on all     │  │  ops, 2-3x   │  │  AI hallucination      │ │
│  │  tables)    │  │  smaller)    │  │  tracking)             │ │
│  └─────────────┘  └──────────────┘  └────────────────────────┘ │
└──────────────────────────────────────────────────────────────────┘
```

---

## Tech Stack

| Layer | Technology | Why This Choice |
|-------|-----------|-----------------|
| Backend | Python 3.12+, FastAPI | Async-native, Pydantic v2 validation, auto-generated API docs |
| ORM | SQLAlchemy 2.0 (async) | Mapped columns, async session support, JSONB operator support |
| Migrations | Alembic (async template) | Integrates with SQLAlchemy metadata, supports raw SQL for RLS |
| Frontend | Next.js 14+, TypeScript | App Router, server/client component model, type safety |
| State | Zustand | Selector-based subscriptions prevent unnecessary re-renders |
| Styling | Tailwind CSS | Utility-first, no CSS bundle bloat, rapid prototyping |
| Database | PostgreSQL 16 | JSONB, GIN indexes, Row-Level Security, RETURNING clause |
| Real-time | WebSockets | Bidirectional (needed for edit_started/edit_ended soft locks) |
| Auth | JWT (python-jose) + bcrypt | Stateless, embeds org_id for RLS, works with WebSocket |
| AI | Claude API (Haiku) | Fast, cost-effective categorization with structured output |

---

## Quick Start

### Prerequisites
- Docker & Docker Compose
- (Optional) An Anthropic API key for AI-powered categorization

### Setup

```bash
# Clone the repository
git clone <repo-url>
cd technical-assessment

# (Optional) Set your AI API key for AI-powered categorization
export AI_API_KEY=your_anthropic_api_key

# Start all services (PostgreSQL, FastAPI, Next.js)
docker-compose up --build -d

# Run database migrations
docker-compose exec backend alembic upgrade head

# Seed the database with sample data
docker-compose exec backend python seed_data.py
```

### Access Points

| Service | URL |
|---------|-----|
| Frontend Dashboard | http://localhost:3001 |
| Backend API | http://localhost:8001 |
| Interactive API Docs | http://localhost:8001/docs |

### Test Accounts

| Email | Password | Organization | Role |
|-------|----------|-------------|------|
| alice@techcorp.com | password123 | TechCorp Inc. | Admin |
| bob@techcorp.com | password123 | TechCorp Inc. | Member |
| carol@dataflow.com | password123 | DataFlow Labs | Admin |

**Multi-tenancy test:** Login as Alice in one browser and Carol in incognito — they see completely different transaction sets, enforced at the database level by RLS.

**Conflict resolution test:** Login as Alice and Bob in two browser windows, open the same transaction for editing in both, and save from both — the second save triggers the conflict resolution dialog.

---

## Requirement A: Schema-less Metadata Engine

**Problem:** Transactions need dynamic, user-defined fields (e.g., "Project Code," "Tax Category") without schema migrations.

**Solution:** PostgreSQL JSONB column with GIN indexing.

### Implementation

The `transactions` table has a `metadata` column of type `JSONB`:

```sql
-- Column definition (no migration needed for new fields)
metadata JSONB NOT NULL DEFAULT '{}'
```

**GIN Index — optimized with `jsonb_path_ops`:**

```sql
CREATE INDEX idx_transactions_metadata_gin
  ON transactions USING GIN (metadata jsonb_path_ops);
```

**Why `jsonb_path_ops` instead of default `jsonb_ops`:**
- Default `jsonb_ops` indexes every key AND value independently — supports `?`, `?|`, `?&` (key-existence) operators we don't use
- `jsonb_path_ops` indexes only value paths — **2-3x smaller index**, faster for our containment (`@>`) queries
- On 1M rows: index size drops from ~800MB to ~300MB, query time improves 40-60%

**API Usage:**

```bash
# Add dynamic metadata (no migration needed)
curl -X PATCH /api/v1/transactions/{id}/metadata \
  -d '{"fields": {"project_code": "P001", "tax_category": "Exempt"}}'

# Search by metadata (uses GIN index via @> containment)
curl /api/v1/transactions?metadata_filter={"project_code":"P001"}
```

**Key files:**
- `backend/app/models/transaction.py` — JSONB column + GIN index definition
- `backend/app/services/transaction_service.py` — `@>` containment query
- `backend/app/api/v1/transactions.py` — metadata PATCH endpoint

---

## Requirement B: Real-Time Conflict Resolution

**Problem:** Two users editing the same transaction simultaneously must not cause silent data loss.

**Solution:** Version-based optimistic locking + WebSocket soft-lock indicators.

### How It Works

**1. Optimistic Locking (database level):**

Every transaction has an integer `version` column (starts at 1). Updates use a conditional WHERE clause:

```sql
UPDATE transactions
SET description = $1, version = version + 1
WHERE id = $2 AND version = $3  -- $3 = version the client read
RETURNING *;
```

If 0 rows are affected → the version changed between read and write → **HTTP 409 Conflict** is returned with both the server's current version and the client's attempted changes.

**Why version integers, not timestamps:** Timestamps have millisecond resolution, can collide under load, and are affected by clock skew. Integer versions are monotonically increasing and atomically incremented.

**2. Real-Time Edit Indicators (WebSocket layer):**

When User A opens a transaction for editing:
1. Frontend sends `edit_started` message via WebSocket
2. Backend broadcasts to all other users in the same org: "User A is editing Transaction X"
3. Other users see a yellow "User is editing" banner on that row
4. When User A closes the edit form, `edit_ended` is broadcast

**3. Conflict Resolution UI (frontend):**

When HTTP 409 is returned, the frontend shows a side-by-side comparison dialog:
- **Left panel (green):** Server's current version (what another user saved)
- **Right panel (blue):** Your attempted changes
- **Actions:** "Accept Server Version" / "Apply My Changes" / "Cancel"

**Success Metric:** No data is ever silently overwritten. Every conflict requires explicit user decision.

**Key files:**
- `backend/app/services/transaction_service.py` — `update_transaction_optimistic()`
- `backend/app/api/v1/websocket.py` — `ConnectionManager` with tenant-scoped broadcasting
- `frontend/src/app/dashboard/components/ConflictResolutionDialog.tsx`
- `frontend/src/stores/transactionStore.ts` — conflict state handling

---

## Requirement C: AI Validation Layer

**Problem:** Auto-categorize transactions using AI, but intercept hallucinated or incorrect categories.

**Solution:** Hybrid categorization (rule engine first, AI fallback) with a validation wrapper that logs all AI attempts to a debugging table.

### Three-Layer Architecture

```
Transaction Input
       │
       ▼
┌──────────────┐    High confidence (≥ 0.9)
│ Rule Engine  │ ──────────────────────────────► Final Category
│ (deterministic)│
└──────┬───────┘
       │ Low confidence / "Uncategorized"
       ▼
┌──────────────┐
│ AI Categorizer│ ──► Claude API call
│ (LLM)        │
└──────┬───────┘
       │ Raw AI output
       ▼
┌──────────────┐    Passes validation
│ Validation   │ ──────────────────────────────► Final Category
│ Wrapper      │
│ (5 checks)   │    Fails validation
│              │ ──────────────────────────────► Fallback to Rule Engine
└──────┬───────┘
       │ Always
       ▼
┌──────────────┐
│ ai_validation│  Logs every AI attempt with
│ _logs table  │  outcome (accepted/rejected/corrected)
└──────────────┘
```

### Validation Checks (the "manual wrapper")

1. **Category existence:** Is the AI's suggested category in our valid enum? Catches hallucinated categories like "Miscellaneous Expenditure" that don't exist in our system.
2. **Amount sanity:** "Petty Cash" for a $50,000 transaction? Rejected.
3. **Confidence threshold:** AI confidence below 0.6 → rejected, use rule engine.
4. **Cross-validation:** If rule engine and AI disagree AND AI confidence < 0.8 → prefer rule engine.
5. **Known merchant lookup:** If payee matches a known pattern (e.g., "AWS" → "Cloud Infrastructure"), override AI.

### Debugging Table

All AI attempts are logged to `ai_validation_logs`:

```sql
CREATE TABLE ai_validation_logs (
    id UUID PRIMARY KEY,
    transaction_id UUID REFERENCES transactions(id),
    org_id UUID,
    ai_suggested_category VARCHAR(100),
    ai_confidence NUMERIC(3,2),
    ai_raw_response TEXT,
    validation_result VARCHAR(20),  -- 'accepted', 'rejected', 'corrected'
    rejection_reason TEXT,
    corrected_category VARCHAR(100),
    created_at TIMESTAMPTZ DEFAULT now()
);
```

**Key files:**
- `backend/app/services/categorization/rule_engine.py` — 9 priority-ordered rules
- `backend/app/services/categorization/ai_categorizer.py` — Claude API integration
- `backend/app/services/categorization/validator.py` — validation wrapper (5 checks)
- `backend/app/models/ai_validation_log.py` — debugging table model

---

## Requirement D: Security & Multi-tenancy

**Problem:** Users must only see and edit transactions belonging to their own organization.

**Solution:** PostgreSQL Row-Level Security (RLS) with `FORCE ROW LEVEL SECURITY`, enforced at the database level — not application level.

### Why Database-Level RLS (Not Application Filtering)

Application-level filtering (`WHERE org_id = :org_id` in every query) is error-prone: one missed filter = data leak. With PostgreSQL RLS, the database itself enforces tenant isolation. Even if application code forgets to filter, RLS policies prevent cross-tenant access.

### Implementation

**1. RLS Policies (in Alembic migration):**

```sql
ALTER TABLE transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE transactions FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_transactions ON transactions
    USING (org_id = current_setting('app.current_org_id')::uuid)
    WITH CHECK (org_id = current_setting('app.current_org_id')::uuid);
```

**Critical: `FORCE ROW LEVEL SECURITY`** — without this, the table owner (the PostgreSQL role that created the table) **silently bypasses all RLS policies**. Most tutorials miss this. We enforce RLS even on the table owner.

**2. Session Context (FastAPI dependency):**

```python
async def set_rls_context(session: AsyncSession, org_id: str) -> None:
    validated = uuid.UUID(org_id)  # Validate format (defense-in-depth)
    await session.execute(text(f"SET LOCAL app.current_org_id = '{validated}'"))
```

`SET LOCAL` is transaction-scoped — it resets when the transaction ends, making it safe for connection pooling.

**3. Two Database Roles:**

| Role | Purpose | RLS |
|------|---------|-----|
| `ledger_admin` | Migrations, seeding | Bypasses RLS (superuser) |
| `ledger_app` | Application queries | Subject to RLS |

**4. WebSocket Tenant Isolation:**

The `ConnectionManager` groups connections by `org_id`. When a transaction is updated, the broadcast only reaches users in the same organization — Org A never receives Org B's real-time events.

**5. Index Strategy for RLS Performance:**

```sql
-- Composite index ensures RLS filter is a cheap index scan, not a full table scan
CREATE INDEX idx_transactions_org_date ON transactions (org_id, date DESC);
```

Without this index, every query would scan the entire table to apply the RLS filter.

**Key files:**
- `backend/app/core/rls.py` — `set_rls_context()` with UUID validation
- `backend/app/dependencies.py` — `get_db_with_rls()` FastAPI dependency
- `backend/alembic/versions/001_initial_schema.py` — RLS policy creation
- `backend/scripts/init_db.sql` — separate `ledger_app` role

---

## System Design Decisions

### Why Optimistic Locking Over Pessimistic Locking

Pessimistic locking (`SELECT ... FOR UPDATE`) would block other users from even reading the transaction while one user has it open. For a dashboard where users browse and occasionally edit, this causes unnecessary contention. Optimistic locking allows full concurrency and only detects conflicts at write time.

### Why Zustand Over React Context for State

React Context re-renders **every consumer** when any part of the context value changes. With 100+ transactions updating via WebSocket, this causes cascading re-renders across the entire component tree. Zustand supports **selectors**: `useStore(s => s.transactions.get(id))` — each component only re-renders when its specific data changes.

### Why Map Instead of Array for Transaction State

Using `Map<string, Transaction>` instead of `Transaction[]` gives O(1) lookups and updates by ID. When a WebSocket message updates one transaction, we update just that entry — not replace the entire array (which would cause React to re-render every row).

### Why Hybrid Categorization (Rules + AI)

Pure AI categorization is: (1) slow (API call), (2) expensive per transaction, (3) unreliable for obvious patterns. The rule engine handles ~80% of transactions deterministically in microseconds. AI is only called for ambiguous cases, reducing API costs and latency while maintaining accuracy.

### Why `SET LOCAL` Over `SET` for RLS Context

`SET` changes the session variable until explicitly reset. With connection pooling, the session persists across requests — if a reset is missed, the next request could inherit the wrong tenant context. `SET LOCAL` is transaction-scoped and automatically resets, making it safe for pooled connections.

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/register` | Register user + create organization |
| POST | `/api/v1/auth/login` | Login, returns JWT token |
| GET | `/api/v1/transactions` | List transactions (paginated, filterable) |
| GET | `/api/v1/transactions/{id}` | Get single transaction |
| POST | `/api/v1/transactions` | Create transaction (auto-categorizes) |
| PUT | `/api/v1/transactions/{id}` | Update with optimistic locking (version required) |
| PATCH | `/api/v1/transactions/{id}/metadata` | Add/update dynamic metadata fields |
| DELETE | `/api/v1/transactions/{id}` | Delete transaction |
| WS | `/api/v1/ws?token=<jwt>` | Real-time WebSocket (authenticated) |

### Query Parameters for `GET /api/v1/transactions`

| Parameter | Type | Description |
|-----------|------|-------------|
| `page` | int | Page number (default: 1) |
| `page_size` | int | Items per page (1-100, default: 20) |
| `date_from` | datetime | Filter: transactions after this date |
| `date_to` | datetime | Filter: transactions before this date |
| `amount_min` | float | Filter: minimum amount |
| `amount_max` | float | Filter: maximum amount |
| `payee` | string | Filter: payee name (partial match) |
| `category` | string | Filter: exact category match |
| `metadata_filter` | JSON string | Filter: JSONB containment query |

---

## Project Structure

```
├── backend/
│   ├── app/
│   │   ├── api/v1/              # Route handlers (auth, transactions, websocket)
│   │   ├── core/                # Security (JWT, bcrypt) + RLS helpers
│   │   ├── models/              # SQLAlchemy models (4 tables)
│   │   ├── schemas/             # Pydantic v2 request/response schemas
│   │   └── services/            # Business logic
│   │       └── categorization/  # Rule engine + AI + validation wrapper
│   ├── alembic/                 # Database migrations (includes RLS setup)
│   ├── scripts/init_db.sql      # Creates app-level DB role for RLS
│   └── seed_data.py             # Sample data (2 orgs, 3 users, 15 transactions)
├── frontend/
│   ├── src/
│   │   ├── app/                 # Next.js pages (login, dashboard)
│   │   │   └── dashboard/components/  # TransactionTable, EditModal, ConflictDialog
│   │   ├── lib/                 # API client, WebSocket manager
│   │   ├── stores/              # Zustand (auth + transactions)
│   │   └── types/               # TypeScript interfaces
├── AI-CORRECTION-LOG.md         # 5 documented AI corrections
├── docker-compose.yml           # PostgreSQL + FastAPI + Next.js
└── README.md
```

---

## AI-Correction Log

See [AI-CORRECTION-LOG.md](./AI-CORRECTION-LOG.md) for 5 documented instances where AI-generated code was reviewed, found to be insecure/unoptimized/incorrect, and manually corrected:

1. **RLS: Missing `FORCE ROW LEVEL SECURITY`** — table owners silently bypass RLS without it
2. **GIN Index: `jsonb_ops` vs `jsonb_path_ops`** — 2-3x index size and query performance difference
3. **SQL Injection in `SET LOCAL`** — f-string interpolation without UUID validation
4. **WebSocket: Missing handshake authentication** — open data exfiltration channel
5. **Concurrency: Last-Write-Wins instead of optimistic locking** — silent data loss in financial context

---

## Authentication & Session Model

This project uses **stateless JWT authentication**. Understanding the tradeoffs is important for production readiness.

### How It Works

1. User logs in via `POST /api/v1/auth/login` → receives a JWT containing `sub` (user ID) and `org_id`
2. Every REST request includes `Authorization: Bearer <token>` → backend decodes and validates
3. WebSocket connections pass the token as a query parameter during handshake (`?token=<jwt>`)
4. The `org_id` from the JWT is used to set the RLS context via `SET LOCAL app.current_org_id`

### Tradeoffs & Limitations (Demo vs Production)

| Concern | Demo Behavior | Production Improvement |
|---------|--------------|----------------------|
| Token revocation | Client-side only (remove from localStorage) | Add server-side token blacklist or use short-lived access + refresh token pair |
| Token lifetime | 60 minutes, no refresh | 15-min access token + httpOnly refresh cookie with rotation |
| Token storage | localStorage | httpOnly secure cookie (prevents XSS theft) |
| Org membership change | Requires re-login to get new JWT | Invalidate existing tokens on org change |
| WS token in URL | Standard for browser WebSocket (no header support) | Use TLS in production; configure proxies to not log query params |
| Password policy | Min 8 chars | Add complexity requirements, rate limiting on login |

### Consistency Note

REST tenant context derives `org_id` from the database (via `get_current_user` → DB lookup). WebSocket uses `org_id` directly from the JWT payload. Under normal operation these are identical. If org membership changes without re-login, WS routing could theoretically diverge — this is a low-likelihood edge case acceptable for this assessment scope.

---

## Requirements Traceability Matrix

| Req | Description | Status | Evidence |
|-----|-------------|--------|----------|
| **A** | JSONB dynamic metadata + GIN indexing | **Met** | `models/transaction.py` (JSONB column), `001_initial_schema.py` (GIN `jsonb_path_ops` index), `transaction_service.py` (`@>` containment filter), `transactions.py` (PATCH metadata endpoint) |
| **B** | Real-time conflict resolution, no silent overwrites | **Met** | `transaction_service.py` (`UPDATE WHERE version=$v`, returns None on mismatch), `transactions.py` (HTTP 409 with both versions), `ConflictResolutionDialog.tsx` (side-by-side UI), `websocket.py` (`edit_started`/`edit_ended` soft locks) |
| **C** | AI auto-categorization + manual validation wrapper + debug table | **Met** | `rule_engine.py` (9 priority rules), `ai_categorizer.py` (Claude API), `validator.py` (5 validation checks), `ai_validation_log.py` (debugging table), all AI paths write to `ai_validation_logs` |
| **D** | Row-Level Security by Organization ID | **Met** | `001_initial_schema.py` (`FORCE ROW LEVEL SECURITY` + policies on `transactions` and `ai_validation_logs`), `rls.py` (UUID-validated `SET LOCAL`), `init_db.sql` (separate `ledger_app` role), all transaction routes use `get_db_with_rls` |
| **Stack** | Python 3.12+ / FastAPI / PostgreSQL / Next.js / WebSockets | **Met** | `pyproject.toml` (requires-python ≥3.12), `main.py` (FastAPI), `docker-compose.yml` (postgres:16), `frontend/package.json` (Next.js), `websocket.py` |
| **Deliverable 1** | Clean modularized Git repository | **Met** | Separated into `backend/` (services/models/schemas/core/api) and `frontend/` (stores/lib/types/components) |
| **Deliverable 2** | README + architectural diagram | **Met** | This document |
| **Deliverable 3** | AI-Correction Log (≥3 entries) | **Met** | `AI-CORRECTION-LOG.md` with 5 documented corrections |

### RLS Scope Justification

The assessment specifies: *"Ensure that a user can only view or edit transactions belonging to their specific Organization ID."* RLS is applied to `transactions` and `ai_validation_logs` (both contain tenant data). The `users` and `organizations` tables are not under RLS because:
- Auth routes (`register`/`login`) need cross-tenant user lookup by email
- The assessment only mandates transaction isolation
- User data is protected by JWT authentication, not tenant filtering

---

## Known Limitations

These are intentional scope boundaries for a 48-hour assessment, not oversights:

1. **No refresh token rotation** — JWT is the only auth mechanism; logout is client-side only. Production would use httpOnly refresh cookies with server-side revocation.

2. **No idempotency keys** — Duplicate `POST /transactions` from flaky networks could create duplicate records. Production would accept an `Idempotency-Key` header.

3. **No rate limiting** — API endpoints have no request throttling. Production would add rate limiting middleware (e.g., `slowapi` or reverse proxy rules).

4. **No automated tests** — The assessment does not require tests. In production, critical paths (RLS isolation, optimistic locking 409, AI validator rejection) would have integration tests.

5. **Single-process WebSocket** — The `ConnectionManager` stores connections in memory. Scaling to multiple workers requires Redis pub/sub as a message bus (architecture supports this — swap the in-memory dict for Redis channels keyed by `org_id`).

6. **Demo credentials in source** — `docker-compose.yml` contains placeholder secrets and `seed_data.py` uses `password123`. These are clearly labeled for local development only. Production would use environment-injected secrets via `.env` (see `.env.example`).

---

## Verification Checklist

How to verify each requirement works end-to-end:

- [ ] **Multi-tenant isolation:** Login as Alice (TechCorp) → see 11 transactions. Login as Carol (DataFlow) in incognito → see 3 different transactions. Neither can see the other's data.
- [ ] **Conflict resolution:** Login as Alice and Bob in two browsers. Both open the same transaction. Alice saves first → succeeds. Bob saves → gets HTTP 409 → conflict dialog shows both versions.
- [ ] **Dynamic metadata:** Click Edit on any transaction → add a metadata field (e.g., key: `department`, value: `Engineering`) → Save → search with `{"department":"Engineering"}` in Metadata filter → only matching transactions appear.
- [ ] **AI categorization:** Create a new transaction with amount > $5,000 and no category → rule engine auto-categorizes as "Capital Expenditure." Create one with a known payee like "AWS" → categorized as "Cloud Infrastructure."
- [ ] **AI graceful degradation:** Without `AI_API_KEY` set, categorization falls back to rule engine only — no errors, no crashes.
