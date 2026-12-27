# TraceIQ — REST & WebSocket API Design

## 1. API Conventions

- **Base Path**: `/api/v1`
- **Content Type**: `application/json`
- **Timestamps**: ISO-8601 UTC (`2026-12-27T04:36:00Z`)
- **Pagination**:
  - Standard resources: `?page=1&page_size=25` (max `100`), returning `{ "items": [...], "total": 120, "page": 1, "page_size": 25 }`
  - High-volume telemetry (`logs`, `events`, `spans`): `?limit=50&cursor=<timestamp_id>`
- **Standard Error Envelope**:
```json
{
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "Error group not found in this project.",
    "details": null,
    "request_id": "req_01J..."
  }
}
```
- **HTTP Status Codes**: `200 OK`, `201 Created`, `202 Accepted` (async ingestion), `204 No Content`, `400 Bad Request`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `413 Payload Too Large`, `422 Unprocessable Entity`, `429 Too Many Requests`.

---

## 2. Authentication & User Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/health` | Public | Liveness & DB/Redis readiness check |
| `POST` | `/api/v1/auth/register` | Public | Register user (creates default personal org optionally) |
| `POST` | `/api/v1/auth/login` | Public | Returns access JWT + sets/returns refresh token |
| `POST` | `/api/v1/auth/refresh` | Refresh Token | Rotates refresh token and issues new access JWT |
| `POST` | `/api/v1/auth/logout` | JWT | Revokes active refresh token |
| `GET` | `/api/v1/auth/me` | JWT | Returns current user profile & org memberships |

---

## 3. Organizations & Teams

| Method | Path | Role | Description |
|--------|------|------|-------------|
| `GET` | `/api/v1/orgs` | Member | List organizations user belongs to |
| `POST` | `/api/v1/orgs` | Authenticated | Create new organization (creator becomes `owner`) |
| `GET` | `/api/v1/orgs/{org_id}` | Member | Get organization details |
| `PATCH` | `/api/v1/orgs/{org_id}` | Admin/Owner | Update organization name/slug |
| `GET` | `/api/v1/orgs/{org_id}/members` | Member | List members & roles |
| `POST` | `/api/v1/orgs/{org_id}/members` | Admin/Owner | Add/invite user by email with role |
| `PATCH` | `/api/v1/orgs/{org_id}/members/{member_id}` | Owner | Change member role |
| `DELETE` | `/api/v1/orgs/{org_id}/members/{member_id}` | Admin/Owner | Remove member |

---

## 4. Projects, Environments & API Keys

| Method | Path | Role | Description |
|--------|------|------|-------------|
| `GET` | `/api/v1/orgs/{org_id}/projects` | Member | List projects in organization |
| `POST` | `/api/v1/orgs/{org_id}/projects` | Admin/Owner | Create project (auto-creates `production`, `staging`, `development` envs) |
| `GET` | `/api/v1/projects/{project_id}` | Member | Get project details |
| `PATCH` | `/api/v1/projects/{project_id}` | Admin/Owner | Update project settings |
| `DELETE` | `/api/v1/projects/{project_id}` | Owner | Delete project |
| `GET` | `/api/v1/projects/{project_id}/environments` | Member | List environments |
| `POST` | `/api/v1/projects/{project_id}/environments` | Admin/Owner | Create environment |
| `GET` | `/api/v1/projects/{project_id}/api-keys` | Member | List API keys (prefix + metadata only; never full secret) |
| `POST` | `/api/v1/projects/{project_id}/api-keys` | Admin/Owner | Generate new API key (plaintext returned **once** in creation response) |
| `POST` | `/api/v1/projects/{project_id}/api-keys/{key_id}/revoke` | Admin/Owner | Revoke API key |

---

## 5. Telemetry Ingestion Gateway (SDK, Agent, OpenTelemetry)

All ingestion endpoints authenticate via `X-TraceIQ-Key: <raw_api_key>` (or `Authorization: Bearer <raw_api_key>`).

| Method | Path | Max Payload | Description |
|--------|------|-------------|-------------|
| `POST` | `/api/v1/ingest/errors` | 256 KB | Ingest exception + stack trace + context (`202 Accepted`) |
| `POST` | `/api/v1/ingest/transactions` | 512 KB | Ingest API performance spans / distributed trace batch (`202 Accepted`) |
| `POST` | `/api/v1/ingest/logs` | 1 MB | Ingest single or batched structured logs (`202 Accepted`) |
| `POST` | `/api/v1/ingest/metrics` | 128 KB | Ingest `psutil` server health metrics (`202 Accepted`) |
| `POST` | `/api/v1/ingest/otlp` | 1 MB | OpenTelemetry JSON span/log bridge (`202 Accepted`) |

Rate-limit response headers included on all ingestion responses:
`X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`.

---

## 6. Observability Query Endpoints (Dashboard & Investigation)

All endpoints below require JWT + membership in the project's organization.

### 6.1 Error Tracking & Grouping
- `GET /api/v1/projects/{project_id}/errors` — Filter by `status`, `level`, `environment`, `search`, `sort` (`last_seen`, `event_count`).
- `GET /api/v1/projects/{project_id}/errors/{group_id}` — Group metadata + latest event stack trace.
- `GET /api/v1/projects/{project_id}/errors/{group_id}/events` — Paginated individual occurrences.
- `PATCH /api/v1/projects/{project_id}/errors/{group_id}` — Update `status` (`unresolved`, `resolved`, `ignored`) or `assigned_to`.

### 6.2 Performance & Distributed Tracing
- `GET /api/v1/projects/{project_id}/performance/summary` — p50, p95, p99 latency, RPM, error rate, top slow routes (`?range=1h|24h|7d`).
- `GET /api/v1/projects/{project_id}/traces` — List root traces with duration and status.
- `GET /api/v1/projects/{project_id}/traces/{trace_id}` — Full span tree/waterfall for a trace.

### 6.3 Server Health
- `GET /api/v1/projects/{project_id}/servers` — List hosts, online/offline status, latest CPU/RAM/Disk.
- `GET /api/v1/projects/{project_id}/servers/{host_id}/metrics` — Time-series metrics (`?range=1h|6h|24h|7d`).

### 6.4 Centralized Logs
- `GET /api/v1/projects/{project_id}/logs` — Filter by `level`, `service`, `trace_id`, `q` (message search), `start`, `end`.

### 6.5 Alerts & Incidents
- `GET /api/v1/projects/{project_id}/alerts` — List alert rules.
- `POST /api/v1/projects/{project_id}/alerts` — Create alert rule.
- `PATCH /api/v1/projects/{project_id}/alerts/{rule_id}` — Enable/disable or update threshold.
- `DELETE /api/v1/projects/{project_id}/alerts/{rule_id}` — Delete rule.
- `GET /api/v1/projects/{project_id}/alerts/triggers` — Recent trigger history.
- `GET /api/v1/projects/{project_id}/incidents` — List incidents.
- `POST /api/v1/projects/{project_id}/incidents` — Manually create incident.
- `PATCH /api/v1/projects/{project_id}/incidents/{incident_id}` — Update status/severity/assignee.
- `POST /api/v1/projects/{project_id}/incidents/{incident_id}/updates` — Post timeline update.

### 6.6 Analytics & Reporting
- `GET /api/v1/projects/{project_id}/analytics/overview` — Combined error trends, latency percentiles, MTTR, and host health summary.
- `GET /api/v1/projects/{project_id}/analytics/export` — Export summary report (JSON/CSV).

---

## 7. Platform Administration

Requires `user.is_superadmin == true`:
- `GET /api/v1/admin/overview` — Total orgs, users, projects, ingestion volume, Celery/DB/Redis health.
- `GET /api/v1/admin/orgs` — List all organizations.
- `GET /api/v1/admin/users` — List users, toggle `is_active`.
- `GET /api/v1/admin/audit-logs` — Searchable platform audit trail.

---

## 8. WebSocket Real-Time Stream

- **Endpoint**: `wss://<host>/ws/v1/projects/{project_id}/stream?token=<access_jwt>`
- **Server -> Client Event Format**:
```json
{
  "type": "error.created",
  "project_id": "uuid",
  "timestamp": "2026-12-27T04:36:00Z",
  "payload": {
    "group_id": "uuid",
    "title": "ValueError: invalid payload",
    "level": "error"
  }
}
```
