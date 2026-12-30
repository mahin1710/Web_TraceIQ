import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.email import email_service
from app.core.rate_limit import rate_limiter
from app.main import app
from app.modules.projects.models import APIKey


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    rate_limiter.reset()
    email_service.outbox.clear()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _create_user_and_org(client: TestClient, email: str, org_name: str):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123", "full_name": "Tester"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}
    org = client.post("/api/v1/orgs", headers=headers, json={"name": org_name})
    assert org.status_code == 201
    return headers, org.json()["id"]


def test_project_lifecycle_environments_and_integration(client):
    headers, org_id = _create_user_and_org(client, "lead@proj.dev", "Proj Org")

    # Create project
    create_resp = client.post(
        f"/api/v1/orgs/{org_id}/projects",
        headers=headers,
        json={
            "name": "Billing API",
            "slug": "billing-api",
            "description": "Core payments service",
            "platform": "fastapi",
        },
    )
    assert create_resp.status_code == 201
    proj = create_resp.json()
    proj_id = proj["id"]
    env_names = {e["name"] for e in proj["environments"]}
    assert env_names == {"development", "staging", "production"}
    assert proj["status"] == "active"

    # Edit project
    patch_resp = client.patch(
        f"/api/v1/projects/{proj_id}",
        headers=headers,
        json={"name": "Billing Service v2", "platform": "django"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["name"] == "Billing Service v2"
    assert patch_resp.json()["platform"] == "django"

    # Archive & unarchive
    arch_resp = client.post(f"/api/v1/projects/{proj_id}/archive", headers=headers)
    assert arch_resp.status_code == 200
    assert arch_resp.json()["status"] == "archived"

    active_list = client.get(f"/api/v1/orgs/{org_id}/projects", headers=headers).json()
    assert len(active_list) == 0
    all_list = client.get(
        f"/api/v1/orgs/{org_id}/projects?include_archived=true", headers=headers
    ).json()
    assert len(all_list) == 1

    unarch_resp = client.post(f"/api/v1/projects/{proj_id}/unarchive", headers=headers)
    assert unarch_resp.status_code == 200
    assert unarch_resp.json()["status"] == "active"

    # Environment create & delete
    env_resp = client.post(
        f"/api/v1/projects/{proj_id}/environments",
        headers=headers,
        json={"name": "qa"},
    )
    assert env_resp.status_code == 201
    qa_id = env_resp.json()["id"]
    assert (
        client.delete(
            f"/api/v1/projects/{proj_id}/environments/{qa_id}", headers=headers
        ).status_code
        == 200
    )

    # Integration guide
    guide = client.get(f"/api/v1/projects/{proj_id}/integration", headers=headers)
    assert guide.status_code == 200
    assert guide.json()["project_slug"] == "billing-api"

    # Delete project
    assert client.delete(f"/api/v1/projects/{proj_id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/projects/{proj_id}", headers=headers).status_code == 404


def test_api_key_hashing_rotation_revocation_and_session_rejection(client, db_session):
    headers, org_id = _create_user_and_org(client, "sec@proj.dev", "Sec Org")
    proj = client.post(
        f"/api/v1/orgs/{org_id}/projects",
        headers=headers,
        json={"name": "Payments", "platform": "python"},
    ).json()
    proj_id = proj["id"]
    prod_env = next(e for e in proj["environments"] if e["name"] == "production")

    # Generate API key (raw_key returned once)
    key_resp = client.post(
        f"/api/v1/projects/{proj_id}/api-keys",
        headers=headers,
        json={"name": "Prod Ingestion Key", "environment_id": prod_env["id"]},
    )
    assert key_resp.status_code == 201
    raw_key = key_resp.json()["raw_key"]
    key_id = key_resp.json()["api_key"]["id"]
    assert raw_key.startswith("tiq_prod_")

    # Stored hashed in DB
    db_key = db_session.scalar(select(APIKey).where(APIKey.id == uuid.UUID(key_id)))
    assert db_key is not None
    assert db_key.key_hash != raw_key
    assert len(db_key.key_hash) == 64

    # List endpoint never exposes raw_key or key_hash
    list_keys = client.get(f"/api/v1/projects/{proj_id}/api-keys", headers=headers).json()
    assert len(list_keys) == 1
    assert "raw_key" not in list_keys[0]
    assert "key_hash" not in list_keys[0]

    # API key MUST NOT work as a user session on dashboard endpoints
    assert (
        client.get(
            f"/api/v1/projects/{proj_id}",
            headers={"Authorization": f"Bearer {raw_key}"},
        ).status_code
        == 401
    )
    assert (
        client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {raw_key}", "X-TraceIQ-Key": raw_key},
        ).status_code
        == 401
    )

    # Rotate key -> old revoked, new raw_key returned once
    rot_resp = client.post(
        f"/api/v1/projects/{proj_id}/api-keys/{key_id}/rotate", headers=headers
    )
    assert rot_resp.status_code == 200
    new_raw = rot_resp.json()["raw_key"]
    new_id = rot_resp.json()["api_key"]["id"]
    assert new_raw != raw_key
    assert new_id != key_id

    # Revoke new key
    rev_resp = client.post(
        f"/api/v1/projects/{proj_id}/api-keys/{new_id}/revoke", headers=headers
    )
    assert rev_resp.status_code == 200
    assert rev_resp.json()["is_active"] is False


def test_cross_tenant_project_and_key_isolation(client):
    headers_a, org_a = _create_user_and_org(client, "a@tenant.dev", "Tenant A")
    headers_b, _ = _create_user_and_org(client, "b@tenant.dev", "Tenant B")

    proj_a = client.post(
        f"/api/v1/orgs/{org_a}/projects",
        headers=headers_a,
        json={"name": "Secret Service", "platform": "fastapi"},
    ).json()
    proj_a_id = proj_a["id"]
    env_a_id = proj_a["environments"][0]["id"]

    key_a_id = client.post(
        f"/api/v1/projects/{proj_a_id}/api-keys",
        headers=headers_a,
        json={"name": "Key A", "environment_id": env_a_id},
    ).json()["api_key"]["id"]

    # Tenant B rejected on all project & key endpoints for Tenant A
    assert client.get(f"/api/v1/orgs/{org_a}/projects", headers=headers_b).status_code == 403
    assert client.get(f"/api/v1/projects/{proj_a_id}", headers=headers_b).status_code == 403
    assert (
        client.patch(
            f"/api/v1/projects/{proj_a_id}",
            headers=headers_b,
            json={"name": "Hijacked"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/projects/{proj_a_id}", headers=headers_b).status_code == 403
    assert (
        client.get(f"/api/v1/projects/{proj_a_id}/api-keys", headers=headers_b).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/projects/{proj_a_id}/api-keys/{key_a_id}/revoke",
            headers=headers_b,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/projects/{proj_a_id}/api-keys/{key_a_id}/rotate",
            headers=headers_b,
        ).status_code
        == 403
    )
