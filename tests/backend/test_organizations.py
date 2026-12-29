import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.email import email_service
from app.core.rate_limit import rate_limiter
from app.main import app
from app.modules.organizations.models import OrganizationInvitation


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


def _register_and_headers(client: TestClient, email: str, name: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123", "full_name": name},
    )
    assert resp.status_code == 201
    token = resp.json()["tokens"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_cross_tenant_isolation_rejected(client):
    owner_a_headers = _register_and_headers(client, "alice@orga.dev", "Alice")
    owner_b_headers = _register_and_headers(client, "bob@orgb.dev", "Bob")

    org_a = client.post(
        "/api/v1/orgs",
        headers=owner_a_headers,
        json={"name": "Org Alpha", "slug": "org-alpha"},
    )
    assert org_a.status_code == 201
    org_a_id = org_a.json()["id"]

    org_b = client.post(
        "/api/v1/orgs",
        headers=owner_b_headers,
        json={"name": "Org Beta", "slug": "org-beta"},
    )
    assert org_b.status_code == 201
    org_b_id = org_b.json()["id"]

    # Each user only sees their own organization
    list_a = client.get("/api/v1/orgs", headers=owner_a_headers).json()
    list_b = client.get("/api/v1/orgs", headers=owner_b_headers).json()
    assert [o["id"] for o in list_a] == [org_a_id]
    assert [o["id"] for o in list_b] == [org_b_id]

    # Alice's member id in Org Alpha
    members_a = client.get(f"/api/v1/orgs/{org_a_id}/members", headers=owner_a_headers).json()
    alice_member_id = members_a[0]["id"]

    # Bob (Org Beta owner) attempts cross-tenant access on Org Alpha -> all rejected with 403
    assert client.get(f"/api/v1/orgs/{org_a_id}", headers=owner_b_headers).status_code == 403
    assert (
        client.patch(
            f"/api/v1/orgs/{org_a_id}",
            headers=owner_b_headers,
            json={"name": "Hacked"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/orgs/{org_a_id}", headers=owner_b_headers).status_code == 403
    assert client.get(f"/api/v1/orgs/{org_a_id}/members", headers=owner_b_headers).status_code == 403
    assert (
        client.patch(
            f"/api/v1/orgs/{org_a_id}/members/{alice_member_id}",
            headers=owner_b_headers,
            json={"role": "viewer"},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/orgs/{org_a_id}/members/{alice_member_id}",
            headers=owner_b_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/orgs/{org_a_id}/invitations",
            headers=owner_b_headers,
            json={"email": "intruder@orgb.dev", "role": "admin"},
        ).status_code
        == 403
    )
    assert (
        client.get(f"/api/v1/orgs/{org_a_id}/invitations", headers=owner_b_headers).status_code
        == 403
    )
    assert (
        client.get(f"/api/v1/orgs/{org_a_id}/activities", headers=owner_b_headers).status_code
        == 403
    )


def test_invitation_rbac_role_assignment_and_activities(client):
    owner_headers = _register_and_headers(client, "owner@acme.dev", "Owner")
    dev_headers = _register_and_headers(client, "dev@acme.dev", "Dev User")
    other_headers = _register_and_headers(client, "other@acme.dev", "Other User")

    org = client.post(
        "/api/v1/orgs",
        headers=owner_headers,
        json={"name": "Acme Corp", "slug": "acme-corp"},
    ).json()
    org_id = org["id"]

    # Owner invites dev@acme.dev as developer
    inv_resp = client.post(
        f"/api/v1/orgs/{org_id}/invitations",
        headers=owner_headers,
        json={"email": "dev@acme.dev", "role": "developer", "expires_in_days": 7},
    )
    assert inv_resp.status_code == 201
    invite_token = email_service.outbox[-1].token
    assert invite_token is not None

    # Wrong user cannot accept someone else's invitation
    wrong_accept = client.post(
        "/api/v1/orgs/invitations/accept",
        headers=other_headers,
        json={"token": invite_token},
    )
    assert wrong_accept.status_code == 403

    # Dev accepts invitation
    accept_resp = client.post(
        "/api/v1/orgs/invitations/accept",
        headers=dev_headers,
        json={"token": invite_token},
    )
    assert accept_resp.status_code == 200
    assert accept_resp.json()["my_role"] == "developer"
    assert accept_resp.json()["member_count"] == 2

    # Developer cannot update org settings or invite members
    assert (
        client.patch(
            f"/api/v1/orgs/{org_id}",
            headers=dev_headers,
            json={"name": "Acme Renamed"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/orgs/{org_id}/invitations",
            headers=dev_headers,
            json={"email": "viewer@acme.dev", "role": "viewer"},
        ).status_code
        == 403
    )

    # Owner promotes developer -> admin, then removes member
    members = client.get(f"/api/v1/orgs/{org_id}/members", headers=owner_headers).json()
    dev_member = next(m for m in members if m["email"] == "dev@acme.dev")
    owner_member = next(m for m in members if m["email"] == "owner@acme.dev")

    role_resp = client.patch(
        f"/api/v1/orgs/{org_id}/members/{dev_member['id']}",
        headers=owner_headers,
        json={"role": "admin"},
    )
    assert role_resp.status_code == 200
    assert role_resp.json()["role"] == "admin"

    # Last owner cannot be demoted
    last_owner_resp = client.patch(
        f"/api/v1/orgs/{org_id}/members/{owner_member['id']}",
        headers=owner_headers,
        json={"role": "admin"},
    )
    assert last_owner_resp.status_code == 400
    assert last_owner_resp.json()["error"]["code"] == "LAST_OWNER_REQUIRED"

    # Remove member
    del_resp = client.delete(
        f"/api/v1/orgs/{org_id}/members/{dev_member['id']}",
        headers=owner_headers,
    )
    assert del_resp.status_code == 200

    # Removed user can no longer access the organization
    assert client.get(f"/api/v1/orgs/{org_id}", headers=dev_headers).status_code == 403

    # Team activities recorded
    activities = client.get(f"/api/v1/orgs/{org_id}/activities", headers=owner_headers).json()
    actions = {a["action"] for a in activities}
    assert {
        "organization.created",
        "invitation.created",
        "invitation.accepted",
        "member.role_updated",
        "member.removed",
    }.issubset(actions)


def test_expired_invitation_rejected(client, db_session):
    owner_headers = _register_and_headers(client, "lead@exp.dev", "Lead")
    user_headers = _register_and_headers(client, "joiner@exp.dev", "Joiner")

    org_id = client.post(
        "/api/v1/orgs",
        headers=owner_headers,
        json={"name": "Expiry Org"},
    ).json()["id"]

    inv_resp = client.post(
        f"/api/v1/orgs/{org_id}/invitations",
        headers=owner_headers,
        json={"email": "joiner@exp.dev", "role": "viewer"},
    )
    assert inv_resp.status_code == 201
    invite_token = email_service.outbox[-1].token
    inv_id = inv_resp.json()["id"]

    # Expire invitation in DB
    inv_row = db_session.scalar(
        select(OrganizationInvitation).where(OrganizationInvitation.id == uuid.UUID(inv_id))
    )
    inv_row.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
    db_session.commit()

    # Listing shows status = expired
    inv_list = client.get(f"/api/v1/orgs/{org_id}/invitations", headers=owner_headers).json()
    assert inv_list[0]["status"] == "expired"

    # Accepting expired invitation fails
    accept_resp = client.post(
        "/api/v1/orgs/invitations/accept",
        headers=user_headers,
        json={"token": invite_token},
    )
    assert accept_resp.status_code == 400
    assert accept_resp.json()["error"]["code"] == "INVALID_OR_EXPIRED_INVITATION"
