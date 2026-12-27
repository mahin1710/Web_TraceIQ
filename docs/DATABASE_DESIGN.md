# TraceIQ — Database Design

## 1. Design Principles

- **ORM & Migrations**: SQLAlchemy 2.0 (async/sync typed models) with Alembic migrations.
- **Primary Keys**: UUID (`uuid.uuid4`) for all entities to prevent enumeration and support distributed generation.
- **Timestamps**: All tables include `created_at` (`TIMESTAMPTZ`, server default `now()`) and `updated_at` where mutable.
- **Tenant Isolation**: Every tenant-owned entity carries `organization_id` (directly or via `project_id` with composite/indexed lookups) and is queried strictly within the authenticated organization scope.
- **JSONB Usage**: Flexible telemetry payloads (stack frames, request headers, tags, log attributes, alert conditions) use PostgreSQL `JSONB` with GIN indexes where filtering is required.

---

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    users ||--o{ organization_members : "belongs to"
    users ||--o{ refresh_tokens : "owns"
    organizations ||--o{ organization_members : "has"
    organizations ||--o{ projects : "owns"
    organizations ||--o{ audit_logs : "records"

    projects ||--o{ environments : "has"
    projects ||--o{ api_keys : "issues"
    projects ||--o{ error_groups : "tracks"
    projects ||--o{ spans : "collects"
    projects ||--o{ server_hosts : "monitors"
    projects ||--o{ log_entries : "collects"
    projects ||--o{ alert_rules : "defines"
    projects ||--o{ incidents : "manages"

    environments ||--o{ api_keys : "scopes"
    environments ||--o{ error_events : "tags"

    error_groups ||--o{ error_events : "contains"
    server_hosts ||--o{ server_metrics : "reports"
    alert_rules ||--o{ alert_triggers : "fires"
    alert_triggers ||--o| incidents : "opens"
    incidents ||--o{ incident_updates : "logs"
```

---

## 3. Core Table Specifications

### 3.1 Identity & Tenancy

#### `users`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `email` | `VARCHAR(255)` | UNIQUE, NOT NULL, INDEX | Lowercase normalized |
| `password_hash` | `VARCHAR(255)` | NOT NULL | Argon2id / bcrypt |
| `full_name` | `VARCHAR(150)` | NOT NULL | |
| `is_active` | `BOOLEAN` | NOT NULL, DEFAULT `true` | |
| `is_superadmin` | `BOOLEAN` | NOT NULL, DEFAULT `false` | Platform admin access |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | |

#### `refresh_tokens`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `user_id` | `UUID` | FK -> `users.id` (CASCADE) | |
| `token_hash` | `VARCHAR(128)` | UNIQUE, NOT NULL | SHA-256 of refresh token |
| `expires_at` | `TIMESTAMPTZ` | NOT NULL | |
| `revoked_at` | `TIMESTAMPTZ` | NULL | |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | |

#### `organizations`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `name` | `VARCHAR(120)` | NOT NULL | |
| `slug` | `VARCHAR(120)` | UNIQUE, NOT NULL, INDEX | URL-safe identifier |
| `plan` | `VARCHAR(32)` | NOT NULL, DEFAULT `'free'` | `free`, `pro`, `enterprise` |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | |

#### `organization_members`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `organization_id` | `UUID` | FK -> `organizations.id` (CASCADE) | |
| `user_id` | `UUID` | FK -> `users.id` (CASCADE) | |
| `role` | `VARCHAR(20)` | NOT NULL | `owner`, `admin`, `member`, `viewer` |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | |
- **Unique Constraint**: `(organization_id, user_id)`

---

### 3.2 Projects, Environments & API Keys

#### `projects`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `organization_id` | `UUID` | FK -> `organizations.id` (CASCADE), INDEX | |
| `name` | `VARCHAR(120)` | NOT NULL | |
| `slug` | `VARCHAR(120)` | NOT NULL | |
| `platform` | `VARCHAR(40)` | NOT NULL, DEFAULT `'python'` | `python`, `fastapi`, `react`, `node`, etc. |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | |
- **Unique Constraint**: `(organization_id, slug)`

#### `environments`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `project_id` | `UUID` | FK -> `projects.id` (CASCADE), INDEX | |
| `name` | `VARCHAR(64)` | NOT NULL | e.g., `production`, `staging`, `development` |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | |
- **Unique Constraint**: `(project_id, name)`

#### `api_keys`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `project_id` | `UUID` | FK -> `projects.id` (CASCADE), INDEX | |
| `environment_id` | `UUID` | FK -> `environments.id` (SET NULL), NULL | Optional env binding |
| `name` | `VARCHAR(100)` | NOT NULL | |
| `key_prefix` | `VARCHAR(16)` | NOT NULL, INDEX | e.g., `tiq_live_a1b2` for display |
| `key_hash` | `VARCHAR(128)` | UNIQUE, NOT NULL | SHA-256 hash of full key |
| `scopes` | `JSONB` | NOT NULL | `["ingest:errors", "ingest:metrics", ...]` |
| `is_active` | `BOOLEAN` | NOT NULL, DEFAULT `true` | |
| `last_used_at` | `TIMESTAMPTZ` | NULL | |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | |

---

### 3.3 Error Tracking & Grouping

#### `error_groups`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `project_id` | `UUID` | FK -> `projects.id` (CASCADE), INDEX | |
| `fingerprint` | `VARCHAR(64)` | NOT NULL | SHA-256 of `(exception_type, top_frame, route)` |
| `title` | `VARCHAR(255)` | NOT NULL | e.g., `ZeroDivisionError: division by zero` |
| `exception_type` | `VARCHAR(128)` | NOT NULL | |
| `culprit` | `VARCHAR(255)` | NULL | Module/function/route |
| `level` | `VARCHAR(16)` | NOT NULL, DEFAULT `'error'` | `fatal`, `error`, `warning` |
| `status` | `VARCHAR(20)` | NOT NULL, DEFAULT `'unresolved'` | `unresolved`, `resolved`, `ignored` |
| `assigned_to` | `UUID` | FK -> `users.id` (SET NULL), NULL | |
| `event_count` | `INTEGER` | NOT NULL, DEFAULT `1` | |
| `first_seen` | `TIMESTAMPTZ` | NOT NULL | |
| `last_seen` | `TIMESTAMPTZ` | NOT NULL, INDEX | |
- **Unique Constraint**: `(project_id, fingerprint)`

#### `error_events`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `project_id` | `UUID` | FK -> `projects.id` (CASCADE), INDEX | |
| `group_id` | `UUID` | FK -> `error_groups.id` (CASCADE), INDEX | |
| `environment_id` | `UUID` | FK -> `environments.id` (SET NULL), NULL | |
| `message` | `TEXT` | NOT NULL | |
| `stack_trace` | `JSONB` | NOT NULL | Array of frames `{file, line, function, code}` |
| `request_context` | `JSONB` | NULL | Method, URL, scrubbed headers |
| `user_context` | `JSONB` | NULL | Scrubbed user id/role |
| `tags` | `JSONB` | NOT NULL, DEFAULT `'{}'` | |
| `release` | `VARCHAR(64)` | NULL | Git SHA or version |
| `trace_id` | `VARCHAR(64)` | NULL, INDEX | Correlation to distributed trace |
| `occurred_at` | `TIMESTAMPTZ` | NOT NULL, INDEX | |

---

### 3.4 Performance & Distributed Tracing

#### `spans`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `project_id` | `UUID` | FK -> `projects.id` (CASCADE), INDEX | |
| `environment_id` | `UUID` | FK -> `environments.id` (SET NULL), NULL | |
| `trace_id` | `VARCHAR(64)` | NOT NULL, INDEX | |
| `span_id` | `VARCHAR(32)` | NOT NULL | |
| `parent_span_id` | `VARCHAR(32)` | NULL | |
| `name` | `VARCHAR(255)` | NOT NULL | e.g., `GET /api/v1/orders` |
| `span_kind` | `VARCHAR(24)` | NOT NULL | `server`, `client`, `db`, `internal` |
| `http_method` | `VARCHAR(10)` | NULL | |
| `route` | `VARCHAR(255)` | NULL, INDEX | |
| `status_code` | `INTEGER` | NULL | |
| `duration_ms` | `DOUBLE PRECISION` | NOT NULL | |
| `attributes` | `JSONB` | NOT NULL, DEFAULT `'{}'` | |
| `started_at` | `TIMESTAMPTZ` | NOT NULL, INDEX | |

---

### 3.5 Server Health Monitoring

#### `server_hosts`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `project_id` | `UUID` | FK -> `projects.id` (CASCADE), INDEX | |
| `hostname` | `VARCHAR(255)` | NOT NULL | |
| `os_info` | `VARCHAR(128)` | NULL | |
| `cpu_cores` | `INTEGER` | NULL | |
| `total_memory_mb` | `INTEGER` | NULL | |
| `status` | `VARCHAR(20)` | NOT NULL, DEFAULT `'online'` | `online`, `offline` |
| `last_heartbeat_at` | `TIMESTAMPTZ` | NOT NULL | |
- **Unique Constraint**: `(project_id, hostname)`

#### `server_metrics`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `project_id` | `UUID` | FK -> `projects.id` (CASCADE), INDEX | |
| `host_id` | `UUID` | FK -> `server_hosts.id` (CASCADE), INDEX | |
| `cpu_percent` | `DOUBLE PRECISION` | NOT NULL | |
| `memory_percent` | `DOUBLE PRECISION` | NOT NULL | |
| `memory_used_mb` | `DOUBLE PRECISION` | NOT NULL | |
| `disk_percent` | `DOUBLE PRECISION` | NOT NULL | |
| `load_avg_1m` | `DOUBLE PRECISION` | NULL | |
| `net_bytes_sent` | `BIGINT` | NULL | |
| `net_bytes_recv` | `BIGINT` | NULL | |
| `recorded_at` | `TIMESTAMPTZ` | NOT NULL, INDEX | |

---

### 3.6 Centralized Logs

#### `log_entries`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `project_id` | `UUID` | FK -> `projects.id` (CASCADE), INDEX | |
| `environment_id` | `UUID` | FK -> `environments.id` (SET NULL), NULL | |
| `level` | `VARCHAR(16)` | NOT NULL, INDEX | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |
| `service` | `VARCHAR(100)` | NOT NULL, INDEX | |
| `message` | `TEXT` | NOT NULL | |
| `trace_id` | `VARCHAR(64)` | NULL, INDEX | |
| `attributes` | `JSONB` | NOT NULL, DEFAULT `'{}'` | GIN index for structured queries |
| `timestamp` | `TIMESTAMPTZ` | NOT NULL, INDEX | |

---

### 3.7 Alerts, Incidents & Audit Logs

#### `alert_rules`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `project_id` | `UUID` | FK -> `projects.id` (CASCADE), INDEX | |
| `name` | `VARCHAR(150)` | NOT NULL | |
| `metric_type` | `VARCHAR(40)` | NOT NULL | `error_count`, `p95_latency`, `cpu_percent`, `memory_percent` |
| `condition_op` | `VARCHAR(8)` | NOT NULL | `gt`, `gte`, `lt` |
| `threshold` | `DOUBLE PRECISION` | NOT NULL | |
| `window_minutes` | `INTEGER` | NOT NULL, DEFAULT `5` | |
| `cooldown_minutes` | `INTEGER` | NOT NULL, DEFAULT `15` | |
| `severity` | `VARCHAR(20)` | NOT NULL, DEFAULT `'warning'` | `info`, `warning`, `critical` |
| `auto_create_incident` | `BOOLEAN` | NOT NULL, DEFAULT `true` | |
| `webhook_url` | `VARCHAR(500)` | NULL | Optional webhook target |
| `is_enabled` | `BOOLEAN` | NOT NULL, DEFAULT `true` | |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | |

#### `alert_triggers`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `rule_id` | `UUID` | FK -> `alert_rules.id` (CASCADE), INDEX | |
| `project_id` | `UUID` | FK -> `projects.id` (CASCADE), INDEX | |
| `observed_value` | `DOUBLE PRECISION` | NOT NULL | |
| `message` | `TEXT` | NOT NULL | |
| `triggered_at` | `TIMESTAMPTZ` | NOT NULL, INDEX | |

#### `incidents`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `project_id` | `UUID` | FK -> `projects.id` (CASCADE), INDEX | |
| `alert_trigger_id` | `UUID` | FK -> `alert_triggers.id` (SET NULL), NULL | |
| `title` | `VARCHAR(255)` | NOT NULL | |
| `severity` | `VARCHAR(20)` | NOT NULL | `sev1`, `sev2`, `sev3` |
| `status` | `VARCHAR(24)` | NOT NULL, DEFAULT `'open'` | `open`, `investigating`, `identified`, `resolved` |
| `assigned_to` | `UUID` | FK -> `users.id` (SET NULL), NULL | |
| `started_at` | `TIMESTAMPTZ` | NOT NULL | |
| `resolved_at` | `TIMESTAMPTZ` | NULL | |

#### `incident_updates`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `incident_id` | `UUID` | FK -> `incidents.id` (CASCADE), INDEX | |
| `author_id` | `UUID` | FK -> `users.id` (SET NULL), NULL | |
| `status` | `VARCHAR(24)` | NOT NULL | |
| `note` | `TEXT` | NOT NULL | |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | |

#### `audit_logs`
| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `UUID` | PK | |
| `organization_id` | `UUID` | FK -> `organizations.id` (CASCADE), INDEX | |
| `actor_id` | `UUID` | FK -> `users.id` (SET NULL), NULL | |
| `action` | `VARCHAR(100)` | NOT NULL | e.g., `api_key.created`, `member.removed` |
| `resource_type` | `VARCHAR(64)` | NOT NULL | |
| `resource_id` | `VARCHAR(64)` | NULL | |
| `metadata` | `JSONB` | NOT NULL, DEFAULT `'{}'` | |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, INDEX | |

---

## 4. Scalability & Retention Notes

- **MVP**: Standard B-tree composite indexes `(project_id, occurred_at DESC)` / `(project_id, timestamp DESC)` / `(project_id, recorded_at DESC)` + GIN indexes on `log_entries.attributes` and `error_events.tags`.
- **Future**: Convert `error_events`, `spans`, `log_entries`, and `server_metrics` to PostgreSQL range-partitioned tables by month/week, enabling instant partition drops for retention policies.
