import re
import secrets
import uuid
from datetime import datetime, timezone

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AppException
from app.core.security import hash_token
from app.modules.auth.models import User
from app.modules.organizations.service import record_activity
from app.modules.projects.models import (
    APIKey,
    Environment,
    PlatformType,
    Project,
    ProjectStatus,
)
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

DEFAULT_ENVIRONMENTS = [
    ("development", False),
    ("staging", False),
    ("production", True),
]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return base or "project"


def _to_project_response(db: Session, project: Project) -> ProjectResponse:
    envs = db.scalars(
        select(Environment)
        .where(Environment.project_id == project.id)
        .order_by(Environment.created_at.asc())
    ).all()
    active_key_count = db.scalar(
        select(func.count(APIKey.id)).where(
            APIKey.project_id == project.id, APIKey.is_active.is_(True)
        )
    ) or 0

    return ProjectResponse(
        id=project.id,
        organization_id=project.organization_id,
        name=project.name,
        slug=project.slug,
        description=project.description,
        platform=PlatformType(project.platform),
        status=ProjectStatus(project.status),
        environments=[EnvironmentResponse.model_validate(e) for e in envs],
        active_key_count=int(active_key_count),
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def _to_api_key_response(key: APIKey, env_name: str) -> APIKeyResponse:
    return APIKeyResponse(
        id=key.id,
        project_id=key.project_id,
        environment_id=key.environment_id,
        environment_name=env_name,
        name=key.name,
        key_prefix=key.key_prefix,
        scopes=key.scopes,
        is_active=key.is_active,
        last_used_at=key.last_used_at,
        revoked_at=key.revoked_at,
        created_at=key.created_at,
    )


def list_org_projects(
    db: Session, organization_id: uuid.UUID, include_archived: bool = False
) -> list[ProjectResponse]:
    stmt = select(Project).where(Project.organization_id == organization_id)
    if not include_archived:
        stmt = stmt.where(Project.status == ProjectStatus.ACTIVE.value)
    rows = db.scalars(stmt.order_by(Project.created_at.desc())).all()
    return [_to_project_response(db, row) for row in rows]


def create_project(
    db: Session, organization_id: uuid.UUID, actor: User, payload: ProjectCreateRequest
) -> ProjectResponse:
    base_slug = payload.slug or _slugify(payload.name)
    slug = base_slug
    existing = db.scalar(
        select(Project).where(
            Project.organization_id == organization_id,
            Project.slug == slug,
        )
    )
    if existing is not None:
        if payload.slug:
            raise AppException(
                code="PROJECT_SLUG_EXISTS",
                message="A project with this identifier already exists in the organization.",
                status_code=status.HTTP_409_CONFLICT,
            )
        slug = f"{base_slug}-{uuid.uuid4().hex[:6]}"

    project = Project(
        organization_id=organization_id,
        name=payload.name,
        slug=slug,
        description=payload.description,
        platform=payload.platform.value,
        status=ProjectStatus.ACTIVE.value,
    )
    db.add(project)
    db.flush()

    for env_name, is_default in DEFAULT_ENVIRONMENTS:
        db.add(Environment(project_id=project.id, name=env_name, is_default=is_default))

    record_activity(
        db,
        organization_id=organization_id,
        actor_id=actor.id,
        action="project.created",
        target_type="project",
        target_id=str(project.id),
        details={"name": project.name, "slug": project.slug, "platform": project.platform},
    )
    db.commit()
    db.refresh(project)
    return _to_project_response(db, project)


def update_project(
    db: Session, project: Project, actor: User, payload: ProjectUpdateRequest
) -> ProjectResponse:
    if payload.name is not None:
        project.name = payload.name.strip()
    if payload.slug is not None and payload.slug != project.slug:
        conflict = db.scalar(
            select(Project).where(
                Project.organization_id == project.organization_id,
                Project.slug == payload.slug,
                Project.id != project.id,
            )
        )
        if conflict is not None:
            raise AppException(
                code="PROJECT_SLUG_EXISTS",
                message="A project with this identifier already exists in the organization.",
                status_code=status.HTTP_409_CONFLICT,
            )
        project.slug = payload.slug
    if payload.description is not None:
        project.description = payload.description.strip() or None
    if payload.platform is not None:
        project.platform = payload.platform.value

    record_activity(
        db,
        organization_id=project.organization_id,
        actor_id=actor.id,
        action="project.updated",
        target_type="project",
        target_id=str(project.id),
        details={"name": project.name, "slug": project.slug},
    )
    db.commit()
    db.refresh(project)
    return _to_project_response(db, project)


def set_project_status(
    db: Session, project: Project, actor: User, new_status: ProjectStatus
) -> ProjectResponse:
    project.status = new_status.value
    record_activity(
        db,
        organization_id=project.organization_id,
        actor_id=actor.id,
        action=f"project.{new_status.value}",
        target_type="project",
        target_id=str(project.id),
        details={"name": project.name},
    )
    db.commit()
    db.refresh(project)
    return _to_project_response(db, project)


def delete_project(db: Session, project: Project, actor: User) -> None:
    org_id = project.organization_id
    proj_id = str(project.id)
    proj_name = project.name
    db.delete(project)
    record_activity(
        db,
        organization_id=org_id,
        actor_id=actor.id,
        action="project.deleted",
        target_type="project",
        target_id=proj_id,
        details={"name": proj_name},
    )
    db.commit()


def list_environments(db: Session, project_id: uuid.UUID) -> list[EnvironmentResponse]:
    rows = db.scalars(
        select(Environment)
        .where(Environment.project_id == project_id)
        .order_by(Environment.created_at.asc())
    ).all()
    return [EnvironmentResponse.model_validate(r) for r in rows]


def create_environment(
    db: Session, project: Project, payload: EnvironmentCreateRequest
) -> EnvironmentResponse:
    existing = db.scalar(
        select(Environment).where(
            Environment.project_id == project.id,
            Environment.name == payload.name,
        )
    )
    if existing is not None:
        raise AppException(
            code="ENVIRONMENT_EXISTS",
            message="An environment with this name already exists in this project.",
            status_code=status.HTTP_409_CONFLICT,
        )

    if payload.is_default:
        for env in db.scalars(select(Environment).where(Environment.project_id == project.id)):
            env.is_default = False

    env = Environment(project_id=project.id, name=payload.name, is_default=payload.is_default)
    db.add(env)
    db.commit()
    db.refresh(env)
    return EnvironmentResponse.model_validate(env)


def delete_environment(db: Session, project: Project, env_id: uuid.UUID) -> None:
    env = db.scalar(
        select(Environment).where(Environment.id == env_id, Environment.project_id == project.id)
    )
    if env is None:
        raise AppException(
            code="ENVIRONMENT_NOT_FOUND",
            message="Environment not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    total = db.scalar(
        select(func.count(Environment.id)).where(Environment.project_id == project.id)
    ) or 0
    if total <= 1:
        raise AppException(
            code="LAST_ENVIRONMENT_REQUIRED",
            message="Project must have at least one environment.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    db.delete(env)
    db.commit()


def _generate_raw_api_key(env_name: str) -> tuple[str, str]:
    env_tag = "prod" if env_name == "production" else "stg" if env_name == "staging" else "dev"
    secret_part = secrets.token_urlsafe(32)
    raw_key = f"tiq_{env_tag}_{secret_part}"
    prefix = raw_key[:16]
    return raw_key, prefix


def list_api_keys(db: Session, project_id: uuid.UUID) -> list[APIKeyResponse]:
    rows = db.scalars(
        select(APIKey)
        .options(joinedload(APIKey.environment))
        .where(APIKey.project_id == project_id)
        .order_by(APIKey.created_at.desc())
    ).all()
    return [_to_api_key_response(row, row.environment.name) for row in rows]


def create_api_key(
    db: Session, project: Project, actor: User, payload: APIKeyCreateRequest
) -> APIKeyCreatedResponse:
    env = db.scalar(
        select(Environment).where(
            Environment.id == payload.environment_id,
            Environment.project_id == project.id,
        )
    )
    if env is None:
        raise AppException(
            code="ENVIRONMENT_NOT_FOUND",
            message="Target environment not found in this project.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    raw_key, prefix = _generate_raw_api_key(env.name)
    record = APIKey(
        project_id=project.id,
        environment_id=env.id,
        name=payload.name.strip(),
        key_prefix=prefix,
        key_hash=hash_token(raw_key),
        scopes=payload.scopes,
        is_active=True,
    )
    db.add(record)
    db.flush()

    record_activity(
        db,
        organization_id=project.organization_id,
        actor_id=actor.id,
        action="api_key.created",
        target_type="api_key",
        target_id=str(record.id),
        details={"project": project.slug, "environment": env.name, "prefix": prefix},
    )
    db.commit()
    db.refresh(record)
    return APIKeyCreatedResponse(
        api_key=_to_api_key_response(record, env.name),
        raw_key=raw_key,
    )


def revoke_api_key(db: Session, project: Project, actor: User, key_id: uuid.UUID) -> APIKeyResponse:
    record = db.scalar(
        select(APIKey)
        .options(joinedload(APIKey.environment))
        .where(APIKey.id == key_id, APIKey.project_id == project.id)
    )
    if record is None:
        raise AppException(
            code="API_KEY_NOT_FOUND",
            message="API key not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if record.is_active:
        record.is_active = False
        record.revoked_at = _utcnow()
        record_activity(
            db,
            organization_id=project.organization_id,
            actor_id=actor.id,
            action="api_key.revoked",
            target_type="api_key",
            target_id=str(record.id),
            details={"project": project.slug, "prefix": record.key_prefix},
        )
        db.commit()
        db.refresh(record)
    return _to_api_key_response(record, record.environment.name)


def rotate_api_key(
    db: Session, project: Project, actor: User, key_id: uuid.UUID
) -> APIKeyCreatedResponse:
    old_key = db.scalar(
        select(APIKey)
        .options(joinedload(APIKey.environment))
        .where(APIKey.id == key_id, APIKey.project_id == project.id)
    )
    if old_key is None:
        raise AppException(
            code="API_KEY_NOT_FOUND",
            message="API key not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    now = _utcnow()
    old_key.is_active = False
    old_key.revoked_at = now

    raw_key, prefix = _generate_raw_api_key(old_key.environment.name)
    new_key = APIKey(
        project_id=project.id,
        environment_id=old_key.environment_id,
        name=old_key.name,
        key_prefix=prefix,
        key_hash=hash_token(raw_key),
        scopes=list(old_key.scopes),
        is_active=True,
    )
    db.add(new_key)
    db.flush()

    record_activity(
        db,
        organization_id=project.organization_id,
        actor_id=actor.id,
        action="api_key.rotated",
        target_type="api_key",
        target_id=str(new_key.id),
        details={
            "project": project.slug,
            "old_prefix": old_key.key_prefix,
            "new_prefix": prefix,
        },
    )
    db.commit()
    db.refresh(new_key)
    return APIKeyCreatedResponse(
        api_key=_to_api_key_response(new_key, old_key.environment.name),
        raw_key=raw_key,
    )


def get_integration_guide(project: Project) -> IntegrationGuideResponse:
    platform = PlatformType(project.platform)
    endpoint = "http://localhost:8000/api/v1/ingest/errors"

    if platform == PlatformType.FASTAPI:
        install_cmd = "pip install traceiq-sdk fastapi"
        snippet = (
            "from fastapi import FastAPI\n"
            "from traceiq_sdk import TraceIQClient, TraceIQMiddleware\n\n"
            'client = TraceIQClient(api_key="<YOUR_TRACEIQ_API_KEY>", environment="production")\n'
            "app = FastAPI()\n"
            "app.add_middleware(TraceIQMiddleware, client=client)\n"
        )
    elif platform == PlatformType.DJANGO:
        install_cmd = "pip install traceiq-sdk django"
        snippet = (
            "# settings.py\n"
            "TRACEIQ = {\n"
            '    "API_KEY": "<YOUR_TRACEIQ_API_KEY>",\n'
            '    "ENVIRONMENT": "production",\n'
            f'    "PROJECT": "{project.slug}",\n'
            "}\n"
            "MIDDLEWARE = [\n"
            '    "traceiq_sdk.django.TraceIQMiddleware",\n'
            "    ...\n"
            "]\n"
        )
    elif platform == PlatformType.GENERIC_HTTP:
        install_cmd = "curl (no SDK required)"
        snippet = (
            f"curl -X POST {endpoint} \\\n"
            '  -H "Content-Type: application/json" \\\n'
            '  -H "X-TraceIQ-Key: <YOUR_TRACEIQ_API_KEY>" \\\n'
            '  -d \'{"message": "Unhandled error", "exception_type": "RuntimeError", "level": "error"}\'\n'
        )
    else:
        install_cmd = "pip install traceiq-sdk"
        snippet = (
            "from traceiq_sdk import TraceIQClient\n\n"
            'client = TraceIQClient(api_key="<YOUR_TRACEIQ_API_KEY>", environment="production")\n\n'
            "try:\n"
            "    1 / 0\n"
            "except Exception as exc:\n"
            "    client.capture_exception(exc)\n"
        )

    return IntegrationGuideResponse(
        project_id=project.id,
        project_slug=project.slug,
        platform=platform,
        ingest_endpoint=endpoint,
        install_command=install_cmd,
        code_snippet=snippet,
    )
