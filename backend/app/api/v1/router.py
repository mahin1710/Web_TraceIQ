from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.modules.auth.router import router as auth_router
from app.modules.errors.router import router as errors_router
from app.modules.ingestion.router import router as ingestion_router
from app.modules.organizations.router import router as organizations_router
from app.modules.projects.router import router as projects_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(organizations_router)
api_v1_router.include_router(projects_router)
api_v1_router.include_router(ingestion_router)
api_v1_router.include_router(errors_router)
