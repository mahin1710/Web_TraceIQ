import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.errors import service
from app.modules.errors.models import ErrorGroupStatus, ErrorLevel
from app.modules.errors.schemas import (
    ErrorGroupDetailResponse,
    ErrorGroupResponse,
    ErrorGroupUpdateRequest,
    ErrorOverviewResponse,
    PaginatedErrorEventsResponse,
    PaginatedErrorGroupsResponse,
)
from app.modules.organizations.models import OrgRole
from app.modules.projects.dependencies import ProjectContext, require_project_role

router = APIRouter(prefix="/projects/{project_id}/errors", tags=["Error Tracking"])


@router.get("/overview", response_model=ErrorOverviewResponse)
def get_error_overview(
    ctx: ProjectContext = Depends(require_project_role(OrgRole.VIEWER)),
    db: Session = Depends(get_db),
) -> ErrorOverviewResponse:
    return service.get_error_overview(db, ctx.project.id)


@router.get("", response_model=PaginatedErrorGroupsResponse)
def list_errors(
    status_filter: ErrorGroupStatus | None = Query(default=None, alias="status"),
    level: ErrorLevel | None = Query(default=None),
    environment: str | None = Query(default=None),
    q: str | None = Query(default=None),
    sort: str = Query(default="last_seen", pattern="^(last_seen|first_seen|event_count)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: ProjectContext = Depends(require_project_role(OrgRole.VIEWER)),
    db: Session = Depends(get_db),
) -> PaginatedErrorGroupsResponse:
    return service.list_error_groups(
        db,
        ctx.project.id,
        status_filter=status_filter,
        level_filter=level,
        environment=environment,
        search=q,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get("/{group_id}", response_model=ErrorGroupDetailResponse)
def get_error_detail(
    group_id: uuid.UUID,
    ctx: ProjectContext = Depends(require_project_role(OrgRole.VIEWER)),
    db: Session = Depends(get_db),
) -> ErrorGroupDetailResponse:
    return service.get_error_group_detail(db, ctx.project.id, group_id)


@router.get("/{group_id}/events", response_model=PaginatedErrorEventsResponse)
def list_error_events(
    group_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: ProjectContext = Depends(require_project_role(OrgRole.VIEWER)),
    db: Session = Depends(get_db),
) -> PaginatedErrorEventsResponse:
    return service.list_group_events(db, ctx.project.id, group_id, page=page, page_size=page_size)


@router.patch("/{group_id}", response_model=ErrorGroupResponse)
def update_error_status(
    group_id: uuid.UUID,
    payload: ErrorGroupUpdateRequest,
    ctx: ProjectContext = Depends(require_project_role(OrgRole.DEVELOPER)),
    db: Session = Depends(get_db),
) -> ErrorGroupResponse:
    return service.update_error_group(db, ctx.project.id, group_id, payload)
