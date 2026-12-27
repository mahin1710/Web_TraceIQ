# TraceIQ — Sequential Development Roadmap

Each phase is self-contained, integrated end-to-end (Backend + Frontend + Tests), and verified before advancing.

---

## Phase 1: Foundation, Infrastructure & Backend Core (MVP)
- Scaffold `backend/` (FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic, structured logging, config, exception handlers).
- Scaffold `infra/` (`docker-compose.yml` for PostgreSQL, Redis, backend, Celery worker, frontend; `.env.example`, `.gitignore`).
- Configure Alembic and initial core tables (`users`, `refresh_tokens`, `organizations`, `organization_members`, `projects`, `environments`, `api_keys`, `audit_logs`).
- **Verification**: Pytest health check & migration smoke tests.

## Phase 2: Authentication, Organizations, Projects & API Keys (MVP)
- Implement `auth`, `organizations`, `projects`, RBAC dependencies, and API key hashing/rotation/revocation.
- Scaffold `frontend/` (React, TypeScript, Vite, Tailwind CSS, shadcn/ui, React Router, TanStack Query).
- Build Login/Register, Dark Navy Sidebar + Light Dashboard Shell + Dark Mode toggle, Org switcher, Project & API Key management UI.
- **Verification**: Pytest auth/tenant-isolation/RBAC tests + Playwright auth & project creation flow.

## Phase 3: Ingestion Gateway, Redaction, Rate Limiting & Celery Pipeline (MVP)
- Implement `core/redaction.py`, `core/rate_limit.py`, payload size guards, and `/api/v1/ingest/*` endpoints.
- Configure Celery worker (`workers/celery_app.py`) and ingestion tasks.
- **Verification**: Pytest tests for PII redaction, oversized payload `413`, rate limiting `429`, and async task processing.

## Phase 4: Application Error Tracking & Grouping (MVP)
- Implement `error_groups` & `error_events` models, deterministic fingerprinting, stack trace storage, and status workflow.
- Build Errors list, Error Group detail, stack trace viewer, event occurrences, and resolve/ignore/assign UI.
- **Verification**: Pytest error grouping & status transition tests + Playwright error investigation test.

## Phase 5: API Performance Monitoring & Distributed Tracing (MVP)
- Implement `spans` model, `/ingest/transactions`, `/ingest/otlp`, p50/p95/p99 aggregation, and trace waterfall queries.
- Build Performance dashboard (Recharts latency/throughput charts, slow routes) and Distributed Trace Waterfall viewer.
- **Verification**: Pytest span ingestion & percentile calculation tests + UI verification.

## Phase 6: Centralized Logs & Server Health Monitoring (MVP)
- Implement `log_entries`, `server_hosts`, `server_metrics`, `/ingest/logs`, `/ingest/metrics`.
- Build `agent/traceiq_agent` using `psutil` to collect and ship real host metrics.
- Build Logs Explorer (level/service/trace_id search) and Server Health dashboard (host cards + CPU/RAM/Disk charts).
- **Verification**: Pytest log/metric ingestion tests + live `traceiq_agent` integration test.

## Phase 7: Real-Time Dashboard, Alerts & Incident Management (MVP)
- Implement Redis Pub/Sub + FastAPI WebSocket manager (`/ws/v1/projects/{project_id}/stream`).
- Implement `alert_rules`, `alert_triggers`, `incidents`, `incident_updates`, Celery alert evaluation & webhook delivery.
- Build Real-Time Overview Dashboard, Alert Rules builder, and Incident timeline UI.
- **Verification**: Pytest alert evaluation, cooldown, incident creation, and WebSocket auth tests.

## Phase 8: Analytics, Reporting, Python SDK & Developer Docs (MVP)
- Implement `analytics` overview & JSON/CSV export endpoints.
- Build `sdk/traceiq_sdk` (exception capture, FastAPI middleware, `@trace_span`, OTel exporter, batching).
- Build Analytics & Reports UI and In-App Developer Documentation page with copyable SDK/Agent snippets.
- **Verification**: Pytest SDK unit/integration tests against local FastAPI ingestion + Playwright analytics test.

## Phase 9: Platform Administration, Demo Seed Script & Full E2E Verification (MVP Complete)
- Implement `admin` module (`/api/v1/admin/*`) and Admin UI (orgs, users, system health, audit logs).
- Create explicit `backend/app/scripts/seed_demo.py` (never used as runtime mock).
- Run full Pytest suite + Playwright E2E suite across all core user journeys.

## Phase 10+: Post-MVP / Future Scalability
- PostgreSQL range partitioning for `error_events`, `spans`, `log_entries`, `server_metrics`.
- Additional notification channels (Slack, Email/SMTP, PagerDuty).
- Additional SDKs (Node.js/TypeScript, Go, Browser RUM).
