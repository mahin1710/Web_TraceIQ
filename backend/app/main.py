import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.health import build_health_payload
from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import request_id_ctx, setup_logging

settings = get_settings()
setup_logging("DEBUG" if settings.DEBUG else "INFO")
logger = logging.getLogger("traceiq.app")


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("Starting %s backend (%s)", settings.APP_NAME, settings.APP_ENV)
    yield
    logger.info("Shutting down %s backend", settings.APP_NAME)


app = FastAPI(
    title=f"{settings.APP_NAME} API",
    version="0.1.0",
    description="TraceIQ Application Monitoring & Error Tracking SaaS API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or f"req_{uuid.uuid4().hex[:12]}"
    token = request_id_ctx.set(req_id)
    start = time.perf_counter()
    try:
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers["X-Request-ID"] = req_id
        logger.info("%s %s -> %s (%.2fms)", request.method, request.url.path, response.status_code, duration_ms)
        return response
    finally:
        request_id_ctx.reset(token)


register_exception_handlers(app)
app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["Health"], summary="Root Health Check")
async def root_health() -> JSONResponse:
    """Report application and real dependency health."""
    payload, http_status = build_health_payload()
    return JSONResponse(status_code=http_status, content=payload)
