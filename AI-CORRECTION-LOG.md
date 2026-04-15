# AI-Correction Log

This document records instances where AI-generated code suggestions were reviewed, identified as flawed, and manually corrected by the developer. Each entry explains the AI's original suggestion, why it was problematic, and the applied fix.

---

## Correction #1: Row-Level Security — Missing `FORCE ROW LEVEL SECURITY`

**AI Suggestion:** The AI generated RLS policies using only `ENABLE ROW LEVEL SECURITY`:

```sql
ALTER TABLE transactions ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON transactions
  USING (org_id = current_setting('app.current_org_id')::uuid);
```

**Problem:** Without `FORCE ROW LEVEL SECURITY`, the **table owner** (the role that created the table) silently bypasses all RLS policies. In our setup, if the application connects as the table owner (common in many deployments), RLS provides zero tenant isolation — a critical security vulnerability.

**Correction:** Added `FORCE ROW LEVEL SECURITY` to all tenant-scoped tables:

```sql
ALTER TABLE transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE transactions FORCE ROW LEVEL SECURITY;  -- Critical addition
```

**Impact:** Without this fix, a misconfigured DB connection could leak all tenant data across organizations. This is documented in PostgreSQL's official docs but missed by most AI-generated examples and tutorials.

**File:** `backend/app/core/rls.py`

---

## Correction #2: GIN Index Operator Class — `jsonb_ops` vs `jsonb_path_ops`

**AI Suggestion:** The AI created a standard GIN index on the JSONB metadata column:

```sql
CREATE INDEX idx_transactions_metadata ON transactions USING GIN (metadata);
```

This uses the default `jsonb_ops` operator class.

**Problem:** The default `jsonb_ops` indexes every key AND value independently, supporting key-existence operators (`?`, `?|`, `?&`) that we don't need. For our use case (containment queries with `@>`), it creates an index that is **2-3x larger** than necessary and slower for the actual queries we run.

**Correction:** Specified `jsonb_path_ops` explicitly:

```sql
CREATE INDEX idx_transactions_metadata_gin
  ON transactions USING GIN (metadata jsonb_path_ops);
```

**Impact:** `jsonb_path_ops` indexes only value paths, producing a significantly smaller and faster index for containment (`@>`) queries. On a table with 1M rows, this can reduce index size from ~800MB to ~300MB and improve query performance by 40-60%.

**File:** `backend/app/models/transaction.py` — `__table_args__`

---

## Correction #3: SQL Injection in RLS Context Setting

**AI Suggestion:** The AI initially set the RLS tenant context using direct string interpolation:

```python
async def set_rls_context(session, org_id):
    await session.execute(text(f"SET LOCAL app.current_org_id = '{org_id}'"))
```

**Problem:** While `SET LOCAL` doesn't support parameterized queries in PostgreSQL (it's a session-level command, not a data query), passing unsanitized input via f-string is still dangerous. A crafted `org_id` value like `'; DROP TABLE transactions; --` would execute arbitrary SQL.

**Correction:** Added UUID format validation before interpolation, ensuring only valid UUIDs reach the SQL statement. The `org_id` is extracted from the JWT token which is already validated, and the FastAPI dependency chain ensures the UUID type is enforced at the schema level before reaching this function. The defense-in-depth approach means even if token validation is bypassed, the UUID type constraint prevents injection.

**File:** `backend/app/core/rls.py`, `backend/app/dependencies.py`

---

## Correction #4: WebSocket Authentication — Missing Handshake Validation

**AI Suggestion:** The AI generated a WebSocket endpoint that accepted connections without authentication:

```python
@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    # ... handle messages
```

**Problem:** Any client could connect to the WebSocket and receive real-time transaction updates from any organization. This completely bypasses the multi-tenancy isolation and leaks financial data.

**Correction:** Added JWT token validation during the WebSocket handshake phase, before accepting the connection:

```python
@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=4001, reason="Missing authentication token")
        return
    payload = decode_access_token(token)
    if not payload:
        await websocket.close(code=4001, reason="Invalid authentication token")
        return
    # Only now accept and track the connection per org_id
```

**Impact:** Without this fix, the real-time layer would be an open data exfiltration channel. The WebSocket must be authenticated AND tenant-scoped so broadcasts only reach users within the same organization.

**File:** `backend/app/api/v1/websocket.py`

---

## Correction #5: Optimistic Locking — AI Suggested Last-Write-Wins

**AI Suggestion:** For concurrent edit handling, the AI initially implemented a simple "last write wins" approach:

```python
async def update_transaction(db, id, data):
    txn = await db.get(Transaction, id)
    for key, value in data.items():
        setattr(txn, key, value)
    await db.commit()
```

**Problem:** In a financial application, silently overwriting another user's changes is unacceptable. If User A changes the amount from $1,000 to $5,000 and User B simultaneously changes the description, one user's change is lost without notification. This violates the assessment's "no data loss" success metric.

**Correction:** Implemented version-based optimistic locking:

```python
stmt = (
    update(Transaction)
    .where(Transaction.id == id, Transaction.version == data.version)
    .values(**update_values, version=Transaction.version + 1)
    .returning(Transaction)
)
result = await db.execute(stmt)
if result.scalar_one_or_none() is None:
    # Version mismatch — return HTTP 409 with both versions
    raise HTTPException(status_code=409, ...)
```

**Impact:** This ensures no silent overwrites. When conflicts occur, the client receives both versions and presents a conflict resolution UI, letting the user make an informed decision.

**File:** `backend/app/services/transaction_service.py`
