# TraceIQ

**TraceIQ** is a centralized application monitoring, error tracking, performance observability, server health, centralized logging, and real-time alerting SaaS platform.

## Architecture & Documentation

- [System Architecture](docs/ARCHITECTURE.md)
- [Database Design](docs/DATABASE_DESIGN.md)
- [API Design](docs/API_DESIGN.md)
- [Security Architecture](docs/SECURITY.md)
- [Development Roadmap](docs/DEVELOPMENT_ROADMAP.md)
- [Project Status](PROJECT_STATUS.md)

## Quick Start

### 1. Environment Configuration
```bash
cp .env.example .env
```

### 2. Run Everything with Docker Compose
```bash
docker compose up --build
```
Services:
- **Frontend**: `http://localhost:5173`
- **Backend API**: `http://localhost:8000`
- **Swagger / OpenAPI Docs**: `http://localhost:8000/docs`
- **Health Endpoints**: `GET /health` and `GET /api/v1/health`

### 3. Run Independently (Local Development)

#### Backend (FastAPI + Celery)
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Run Celery worker (in a separate terminal with Redis running):
```bash
cd backend
celery -A app.workers.celery_app:celery_app worker --loglevel=info
```

Run Backend Tests:
```bash
cd backend
pytest -v
```

#### Frontend (React + Vite + Tailwind + shadcn/ui)
```bash
cd frontend
npm install
npm run dev
```

Build Frontend:
```bash
cd frontend
npm run build
```
