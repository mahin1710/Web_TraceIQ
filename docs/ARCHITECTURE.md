# TraceIQ — System Architecture

## 1. Overview & Architectural Philosophy

**TraceIQ** is a centralized observability, application error tracking, performance monitoring, server health, and alerting SaaS platform.

### Core Architectural Principles
- **Modular Monolith First**: All backend domain modules live inside a single FastAPI application (`backend/app/modules/`) with clear internal boundaries, shared database transactions where needed, and zero premature microservice overhead.
- **Async Ingestion & Background Processing**: High-volume telemetry (errors, traces, logs, server metrics) is validated at the HTTP edge, scrubbed for sensitive data, and enqueued onto Redis/Celery so ingestion endpoints remain fast and resilient under load.
- **Strict Tenant Isolation**: Every organization owns its projects, keys, telemetry, alerts, and incidents. Tenant boundaries are enforced at the API dependency layer and database query layer.
- **MVP vs. Future Scalability**: The modular monolith scales horizontally (stateless API + Celery workers + Redis) and prepares for future time-series partitioning, read replicas, or service extraction without rewriting domain logic.

---

## 2. Existing Workspace Assessment

Inspection of `c:\Users\mahed\Desktop\TraceIQ` prior to implementation:
- **Existing Files**: None (newly initialized Git repository on `main`, connected to `Web_TraceIQ`).
- **Available Local Runtimes**: Python `3.12.10`, Node.js `v24.22.1`.
- **Note**: Docker CLI was not detected in the current local `PATH`; Docker and Docker Compose configurations will be authored under `infra/` for containerized deployment and local orchestration once Docker Desktop/Engine is available.

---

## 3. Complete Repository & Folder Structure

```text
TraceIQ/
├── backend/                          # FastAPI Modular Monolith
│   ├── alembic/                      # Database migrations
│   │   ├── versions/
│   │   └── env.py
│   ├── app/
│   │   ├── core/                     # Config, security, logging, rate-limit, redaction, exceptions
│   │   │   ├── config.py
│   │   │   ├── database.py
│   │   │   ├── logging.py
│   │   │   ├── rate_limit.py
│   │   │   ├── redaction.py
│   │   │   ├── security.py
│   │   │   └── websocket_manager.py
│   │   ├── modules/                  # Domain modules (clean boundaries)
│   │   │   ├── auth/                 # Users, JWT, refresh tokens
│   │   │   ├── organizations/        # Orgs, memberships, RBAC
│   │   │   ├── projects/             # Projects, environments, API keys
│   │   │   ├── ingestion/            # Unified ingestion gateway & schemas
│   │   │   ├── errors/               # Error grouping, fingerprinting, stack traces
│   │   │   ├── performance/          # API latency, transactions, distributed traces/spans
│   │   │   ├── servers/              # Host registration & psutil server metrics
│   │   │   ├── logs/                 # Centralized structured logs
│   │   │   ├── alerts/               # Alert rules, thresholds, evaluation
│   │   │   ├── incidents/            # Incident lifecycle, timeline updates
│   │   │   ├── analytics/            # Aggregations, trends, reports
│   │   │   └── admin/                # Platform-wide admin & audit logs
│   │   ├── workers/                  # Celery app & async tasks
│   │   │   ├── celery_app.py
│   │   │   └── tasks/
│   │   │       ├── ingest_tasks.py
│   │   │       ├── alert_tasks.py
│   │   │       └── maintenance_tasks.py
│   │   ├── scripts/                  # Explicit seed_demo.py (never auto-used as mock)
│   │   └── main.py                   # FastAPI entrypoint, routers, WS, middleware
│   ├── pyproject.toml
│   └── requirements.txt
├── frontend/                         # React + TypeScript + Vite SPA
│   ├── src/
│   │   ├── api/                      # Typed API client & TanStack Query hooks
│   │   ├── components/
│   │   │   ├── ui/                   # shadcn/ui primitives
│   │   │   ├── layout/               # Dark navy/charcoal sidebar, topbar, theme toggle
│   │   │   └── charts/               # Recharts wrappers
│   │   ├── features/                 # Feature-sliced UI modules matching backend
│   │   │   ├── auth/
│   │   │   ├── organizations/
│   │   │   ├── projects/
│   │   │   ├── dashboard/
│   │   │   ├── errors/
│   │   │   ├── performance/
│   │   │   ├── traces/
│   │   │   ├── servers/
│   │   │   ├── logs/
│   │   │   ├── alerts/
│   │   │   ├── incidents/
│   │   │   ├── analytics/
│   │   │   ├── docs/                 # In-app Developer Documentation
│   │   │   └── admin/
│   │   ├── hooks/
│   │   ├── lib/
│   │   ├── router/
│   │   └── main.tsx
│   ├── package.json
│   ├── tailwind.config.ts
│   └── vite.config.ts
├── sdk/                              # Custom Python Monitoring SDK
│   └── traceiq_sdk/
│       ├── client.py                 # Transport, batching, retry, PII scrubbing
│       ├── middleware.py             # FastAPI / WSGI auto-instrumentation
│       ├── otel.py                   # OpenTelemetry exporter / bridge
│       ├── decorators.py             # @capture_exceptions, @trace_span
│       └── pyproject.toml
├── agent/                            # Python Server Monitoring Agent
│   └── traceiq_agent/
│       ├── collector.py              # psutil CPU, RAM, disk, network, load
│       ├── sender.py                 # Authenticated periodic push to /ingest/metrics
│       ├── cli.py
│       └── pyproject.toml
├── infra/                            # Containerization & Deployment
│   ├── Dockerfile.backend
│   ├── Dockerfile.frontend
│   ├── Dockerfile.worker
│   ├── docker-compose.yml
│   └── nginx.conf
├── tests/                            # Automated Test Suites
│   ├── backend/                      # Pytest unit & integration tests
│   ├── sdk/                          # SDK & agent tests
│   └── e2e/                          # Playwright end-to-end tests
├── docs/                             # Architecture & Design Documentation
├── PROJECT_STATUS.md
└── README.md
```

---

## 4. High-Level System Architecture

```mermaid
flowchart LR
    subgraph Clients["Monitored Apps & Infrastructure"]
        SDK["TraceIQ Python SDK / OTel"]
        Agent["TraceIQ Server Agent (psutil)"]
        Browser["Developer Browser (React SPA)"]
    end

    subgraph Edge["API & Real-Time Layer (FastAPI)"]
        API["REST API + Ingestion Gateway"]
        WS["WebSocket Manager"]
    end

    subgraph Queue["Async & Pub/Sub (Redis)"]
        Broker["Celery Broker (Queues)"]
        PubSub["Redis Pub/Sub Channels"]
        RL["Rate Limiter Counters"]
    end

    subgraph Workers["Background Workers (Celery)"]
        IngestW["Ingestion & Grouping Worker"]
        AlertW["Alert & Incident Worker"]
        MaintW["Retention & Rollup Worker"]
    end

    subgraph Storage["Primary Data Store"]
        PG[("PostgreSQL 16")]
    end

    SDK -->|"HTTPS + X-TraceIQ-Key"| API
    Agent -->|"HTTPS + X-TraceIQ-Key"| API
    Browser -->|"HTTPS + JWT"| API
    Browser <-->|"WSS + JWT"| WS

    API --> RL
    API -->|"Enqueue Scrubbed Payload"| Broker
    Broker --> IngestW
    IngestW --> PG
    IngestW -->|"Publish Live Event"| PubSub
    IngestW -->|"Trigger Check"| AlertW
    AlertW --> PG
    AlertW -->|"Publish Alert/Incident"| PubSub
    MaintW --> PG
    PubSub --> WS
    API <--> PG
```

---

## 5. Module Responsibilities (17 Core Modules)

| # | Module | Backend Owner | Frontend Owner | Responsibility |
|---|--------|---------------|----------------|----------------|
| 1 | Authentication & User Management | `modules/auth` | `features/auth` | Registration, login, JWT access + rotated refresh tokens, password hashing, profile. |
| 2 | Organization & Team Management | `modules/organizations` | `features/organizations` | Multi-tenant orgs, member invitations, RBAC (`owner`, `admin`, `member`, `viewer`). |
| 3 | Project Management | `modules/projects` | `features/projects` | Projects per org, platform type, alert defaults, project settings. |
| 4 | API Key & Environment Management | `modules/projects` | `features/projects` | Environments (`production`, `staging`, `dev`), hashed API keys, rotation, revocation. |
| 5 | Application Error Tracking | `modules/errors` | `features/errors` | Capture exceptions, request/user/release context, environment filtering. |
| 6 | Error Grouping & Stack Traces | `modules/errors` | `features/errors` | Deterministic fingerprinting, stack frames, status workflow (`unresolved`/`resolved`/`ignored`). |
| 7 | API Performance Monitoring | `modules/performance` | `features/performance` | Endpoint latency (p50/p95/p99), throughput, error rate, slow routes. |
| 8 | Server Health Monitoring | `modules/servers` | `features/servers` | Host inventory, CPU, memory, disk, network, load average via `psutil` agent. |
| 9 | Centralized Logs | `modules/logs` | `features/logs` | Structured log ingestion, level/service/trace filtering, live tailing. |
| 10 | Distributed Tracing | `modules/performance` | `features/traces` | Trace waterfall (`trace_id`, `span_id`, `parent_span_id`), OTel compatibility. |
| 11 | Real-Time Dashboard | `core/websocket_manager` + `modules/analytics` | `features/dashboard` | Live error stream, throughput, active hosts, open incidents via WebSockets. |
| 12 | Alert Management | `modules/alerts` | `features/alerts` | Threshold & rate rules (error spike, latency, CPU/RAM), cooldowns, trigger history. |
| 13 | Incident Management | `modules/incidents` | `features/incidents` | Incident creation (auto from alerts or manual), severity, assignee, timeline updates. |
| 14 | Analytics & Reporting | `modules/analytics` | `features/analytics` | Time-series rollups, release health, MTTR, exportable summaries. |
| 15 | Python Monitoring SDK | `sdk/traceiq_sdk` | `features/docs` | Exception capture, FastAPI middleware, span tracing, OTel bridge, batching. |
| 16 | Developer Documentation | `docs/` | `features/docs` | Interactive setup guides, SDK snippets, API key & agent onboarding. |
| 17 | Platform Administration | `modules/admin` | `features/admin` | Super-admin overview, org/user governance, system health, audit log viewer. |

---

## 6. Event Ingestion Pipeline

```mermaid
sequenceDiagram
    participant App as App (SDK / Agent / OTel)
    participant GW as FastAPI Ingestion Gateway
    participant Sec as Rate Limit & Scrubber
    participant Q as Redis / Celery Queue
    participant W as Ingestion Worker
    participant DB as PostgreSQL
    participant WS as Redis Pub/Sub -> WebSocket

    App->>GW: POST /api/v1/ingest/{type} (X-TraceIQ-Key)
    GW->>GW: Verify API key hash & project/env active
    GW->>Sec: Check payload size (<=256KB/event) & Redis rate limit
    Sec->>Sec: Validate Pydantic schema & redact PII/secrets
    Sec->>Q: Enqueue task (ingest_event)
    GW-->>App: 202 Accepted { event_id }
    Q->>W: Consume task
    W->>W: Compute error fingerprint (if error)
    W->>DB: Upsert ErrorGroup / Insert Event, Span, Log, or Metric
    W->>WS: Publish summary event to org:{id}:project:{id}
    W->>Q: Enqueue evaluate_alerts(project_id, metric_type)
```

---

## 7. Real-Time Communication Architecture

- **Transport**: FastAPI WebSocket endpoint at `/ws/v1/projects/{project_id}/stream?token=<jwt>`.
- **Authentication & Isolation**: JWT is validated on handshake; user membership in the project's organization is verified before accepting the socket.
- **Pub/Sub Fan-Out**: Celery workers and API handlers never hold WebSocket references directly. They publish JSON messages to Redis Pub/Sub channels (`traceiq:ws:project:{project_id}`).
- **FastAPI Subscriber**: Each API instance subscribes to active project channels and forwards messages to connected WebSocket clients in that project room.
- **Event Types**: `error.created`, `error.group_updated`, `log.ingested`, `metric.server`, `alert.triggered`, `incident.updated`.

---

## 8. Background Processing Workflow (Celery)

Three dedicated logical queues (run by Celery workers, scaled independently when needed):
1. **`ingest` queue**: Processes error events (fingerprinting + grouping), trace spans, structured logs, and server metrics.
2. **`alerts` queue**: Evaluates alert rules against recent time windows, enforces cooldowns, creates `alert_triggers`, and opens `incidents` when configured.
3. **`maintenance` queue (Celery Beat)**:
   - Periodic metric/analytics rollups.
   - Data retention enforcement (e.g., pruning old raw logs/metrics beyond retention window).
   - Stale server heartbeat detection (marking hosts offline if no metrics received within threshold).

---

## 9. MVP vs. Future Functionality

| Area | MVP (Initial Production Build) | Future Scalability Enhancements |
|------|--------------------------------|---------------------------------|
| **Backend Topology** | Single FastAPI modular monolith + Celery workers | Extract `ingestion` or `alerts` into standalone services if traffic demands |
| **Database** | PostgreSQL 16 with indexed tables & JSONB | Declarative monthly/weekly table partitioning (or TimescaleDB) for `error_events`, `logs`, `server_metrics`, `spans` |
| **Alert Channels** | In-app alerts, Incidents, Webhook notifications | Email (SMTP/SES), Slack, PagerDuty, Discord native integrations |
| **SDKs** | Python SDK (`traceiq_sdk`), OTel bridge, `psutil` agent | Node.js/TypeScript, Go, and browser RUM SDKs |
| **Search** | PostgreSQL `ILIKE` + GIN indexes on JSONB attributes | Dedicated full-text search (OpenSearch / ClickHouse) for petabyte-scale logs |
