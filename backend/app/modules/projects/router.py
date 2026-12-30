import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.schemas import MessageResponse
from app.modules.organizations.dependencies import OrgContext, require_org_role
from app.modules.organizations.models import OrgRole
from app.modules.projects import service
from app.modules.projects.dependencies import ProjectContext, require_project_role
from app.modules.projects.models import ProjectStatus
from app.modules.projects.schemas import (
    APIKeyCreatedResponse,
    APIKeyCreateRequest,
    APIKeyResponse,
    EnvironmentCreateRequest,
    EnvironmentResponse,
    IntegrationGuideResponse,
    ProjectCreateRequest,
    ProjectResponse,
    ProjectUpdateRequest,
)

router = APIRouter(tags=["Projects & API Keys"])


@router.get("/orgs/{org_id}/projects", response_model=list[ProjectResponse])
def list_org_projects(
    include_archived: bool = Query(default=False),
    ctx: OrgContext = Depends(require_org_role(OrgRole.VIEWER)),
    db: Session = Depends(get_db),
) -> list[ProjectResponse]:
    return service.list_org_projects(db, ctx.organization.id, include_archived=include_archived)


@router.post(
    "/orgs/{org_id}/projects",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_project(
    payload: ProjectCreateRequest,
    ctx: OrgContext = Depends(require_org_role(OrgRole.ADMIN)),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return service.create_project(db, ctx.organization.id, ctx.user, payload)


@router.get("/projects/{project_id}", response_model=ProjectResponse)
def get_project(
    ctx: ProjectContext = Depends(require_project_role(OrgRole.VIEWER)),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return service._to_project_response(db, ctx.project)


@router.patch("/projects/{project_id}", response_model=ProjectResponse)
def update_project(
    payload: ProjectUpdateRequest,
    ctx: ProjectContext = Depends(require_project_role(OrgRole.ADMIN)),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return service.update_project(db, ctx.project, ctx.user, payload)


@router.post("/projects/{project_id}/archive", response_model=ProjectResponse)
def archive_project(
    ctx: ProjectContext = Depends(require_project_role(OrgRole.ADMIN)),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return service.set_project_status(db, ctx.project, ctx.user, ProjectStatus.ARCHIVED)


@router.post("/projects/{project_id}/unarchive", response_model=ProjectResponse)
def unarchive_project(
    ctx: ProjectContext = Depends(require_project_role(OrgRole.ADMIN)),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return service.set_project_status(db, ctx.project, ctx.user, ProjectStatus.ACTIVE)


@router.delete("/projects/{project_id}", response_model=MessageResponse)
def delete_project(
    ctx: ProjectContext = Depends(require_project_role(OrgRole.ADMIN)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.delete_project(db, ctx.project, ctx.user)
    return MessageResponse(message="Project deleted.")


@router.get("/projects/{project_id}/environments", response_model=list[EnvironmentResponse])
def list_environments(
    ctx: ProjectContext = Depends(require_project_role(OrgRole.VIEWER)),
    db: Session = Depends(get_db),
) -> list[EnvironmentResponse]:
    return service.list_environments(db, ctx.project.id)


@router.post(
    "/projects/{project_id}/environments",
    response_model=EnvironmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_environment(
    payload: EnvironmentCreateRequest,
    ctx: ProjectContext = Depends(require_project_role(OrgRole.ADMIN)),
    db: Session = Depends(get_db),
) -> EnvironmentResponse:
    return service.create_environment(db, ctx.project, payload)


@router.delete("/projects/{project_id}/environments/{env_id}", response_model=MessageResponse)
def delete_environment(
    env_id: uuid.UUID,
    ctx: ProjectContext = Depends(require_project_role(OrgRole.ADMIN)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.delete_environment(db, ctx.project, env_id)
    return MessageResponse(message="Environment deleted.")


@router.get("/projects/{project_id}/api-keys", response_model=list[APIKeyResponse])
def list_api_keys(
    ctx: ProjectContext = Depends(require_project_role(OrgRole.VIEWER)),
    db: Session = Depends(get_db),
) -> list[APIKeyResponse]:
    return service.list_api_keys(db, ctx.project.id)


@router.post(
    "/projects/{project_id}/api-keys",
    response_model=APIKeyCreatedResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_api_key(
    payload: APIKeyCreateRequest,
    ctx: ProjectContext = Depends(require_project_role(OrgRole.ADMIN)),
    db: Session = Depends(get_db),
) -> APIKeyCreatedResponse:
    return service.create_api_key(db, ctx.project, ctx.user, payload)


@router.post("/projects/{project_id}/api-keys/{key_id}/revoke", response_model=APIKeyResponse)
def revoke_api_key(
    key_id: uuid.UUID,
    ctx: ProjectContext = Depends(require_project_role(OrgRole.ADMIN)),
    db: Session = Depends(get_db),
) -> APIKeyResponse:
    return service.revoke_api_key(db, ctx.project, ctx.user, key_id)


@router.post("/projects/{project_id}/api-keys/{key_id}/rotate", response_model=APIKeyCreatedResponse)
def rotate_api_key(
    key_id: uuid.UUID,
    ctx: ProjectContext = Depends(require_project_role(OrgRole.ADMIN)),
    db: Session = Depends(get_db),
) -> APIKeyCreatedResponse:
    return service.rotate_api_key(db, ctx.project, ctx.user, key_id)


@router.get("/projects/{project_id}/integration", response_model=IntegrationGuideResponse)
def get_integration_guide(
    ctx: ProjectContext = Depends(require_project_role(OrgRole.VIEWER)),
) -> IntegrationGuideResponse:
    return service.get_integration_guide(ctx.project)
