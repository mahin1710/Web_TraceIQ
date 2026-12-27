# TraceIQ — Security & Tenant Isolation Architecture

## 1. Authentication Strategy

- **Password Storage**: Passwords hashed using `Argon2id` (via `passlib` / `argon2-cffi`, fallback `bcrypt` if needed), never stored or logged in plaintext.
- **JWT Access Tokens**: Short-lived (15–30 minutes), signed with `HS256` (configurable secret from environment, never hardcoded in production). Contains `sub` (user_id), `exp`, `iat`, `type: "access"`.
- **Refresh Tokens**: Cryptographically random opaque tokens stored as SHA-256 hashes in `refresh_tokens`, rotated on every `/auth/refresh` call, and revocable on logout or password change.

---

## 2. Organization-Level Tenant Isolation

Every tenant-scoped API route enforces isolation through FastAPI dependency injection:

1. `get_current_user` validates the JWT and loads the active `User`.
2. `get_org_member(org_id)` verifies an `OrganizationMember` record exists for `(org_id, user.id)`.
3. `get_project_access(project_id)` resolves `project.organization_id`, verifies membership, and checks the required RBAC role.
4. **Database Queries**: All repository/service queries filter explicitly by `project_id` or `organization_id` derived from the verified tenant context—never trusting client-supplied `organization_id` in request bodies without membership verification.

### RBAC Permission Matrix

| Action | `owner` | `admin` | `member` | `viewer` |
|--------|---------|---------|----------|----------|
| View dashboards, errors, traces, logs, servers | Yes | Yes | Yes | Yes |
| Resolve/ignore errors, update incidents | Yes | Yes | Yes | No |
| Create/edit alert rules | Yes | Yes | Yes | No |
| Create/delete projects, manage API keys | Yes | Yes | No | No |
| Invite/remove org members | Yes | Yes | No | No |
| Change member roles, delete org | Yes | No | No | No |

---

## 3. API Key Security (SDK & Agent Ingestion)

- **Format**: `tiq_live_<32_random_hex_chars>` (or `tiq_test_...`).
- **Storage**: Only `key_prefix` (first 12 chars) and `SHA-256(raw_key)` are stored in `api_keys`. The raw key is shown **once** upon creation and cannot be retrieved later.
- **Validation**: Ingestion endpoints hash the incoming `X-TraceIQ-Key` header using constant-time comparison / indexed hash lookup, check `is_active`, and bind the event strictly to that key's `project_id` and optional `environment_id`.

---

## 4. Payload Protection & Abuse Prevention

- **Payload Size Limits**: Enforced at middleware/gateway before parsing large bodies (`256 KB` for single errors, `512 KB` for trace batches, `1 MB` for log/OTLP batches, `128 KB` for server metrics). Oversized requests fail fast with `413 Payload Too Large`.
- **Rate Limiting**: Redis sliding-window / token-bucket limiter keyed by `api_key_id` and client IP (e.g., default 1,000 events/min per key, configurable per plan). Exceeding limits returns `429 Too Many Requests` with `Retry-After`.
- **Strict Validation**: Pydantic v2 schemas validate field types, string lengths, and array bounds (e.g., max 100 stack frames per error, max 200 spans per batch).

---

## 5. Sensitive Data Redaction (PII & Secret Scrubbing)

Before any telemetry payload is enqueued or persisted, `core/redaction.py` recursively scrubs dictionaries, headers, query strings, and log attributes:

- **Redacted Keys (case-insensitive substring match)**:
  `password`, `passwd`, `secret`, `token`, `api_key`, `apikey`, `authorization`, `cookie`, `set-cookie`, `x-api-key`, `x-traceiq-key`, `credit_card`, `card_number`, `cvv`, `ssn`, `private_key`.
- **Pattern Scrubbing**: Regex detection for Bearer tokens, JWTs (`eyJ...`), and GitHub/AWS-style key prefixes in string values.
- **Replacement**: Redacted values are replaced with `"[REDACTED]"`.
- **SDK-Side Scrubbing**: `traceiq_sdk` also performs pre-flight scrubbing before data leaves the monitored application.

---

## 6. Web & Operational Security

- **CORS**: Explicit origin allowlist configured via `CORS_ORIGINS` env var.
- **SQL Injection**: Prevented via SQLAlchemy 2.0 parameterized queries; no raw string interpolation.
- **Audit Logging**: Sensitive mutations (login failures, API key creation/revocation, role changes, project deletion) are recorded in `audit_logs`.
- **Secrets Management**: All secrets (`JWT_SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`) are loaded from environment variables (`.env` excluded via `.gitignore`).
