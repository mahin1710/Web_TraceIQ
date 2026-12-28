import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.email import email_service
from app.core.rate_limit import rate_limiter
from app.main import app
from app.modules.auth.models import User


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


def _register(client: TestClient, email: str = "alex@traceiq.dev", password: str = "SecurePass123"):
    return client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": "Alex Rivera"},
    )


def test_register_and_login_flow(client, db_session):
    reg_resp = _register(client)
    assert reg_resp.status_code == 201
    reg_data = reg_resp.json()
    assert reg_data["user"]["email"] == "alex@traceiq.dev"
    assert reg_data["user"]["is_verified"] is False
    assert "password_hash" not in reg_data["user"]
    assert reg_data["tokens"]["access_token"]
    assert reg_data["tokens"]["refresh_token"]

    # Password stored as Argon2 hash, never plaintext
    db_user = db_session.scalar(select(User).where(User.email == "alex@traceiq.dev"))
    assert db_user is not None
    assert db_user.password_hash.startswith("$argon2")
    assert db_user.password_hash != "SecurePass123"

    # Duplicate registration blocked
    dup_resp = _register(client)
    assert dup_resp.status_code == 409

    # Login succeeds
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "alex@traceiq.dev", "password": "SecurePass123"},
    )
    assert login_resp.status_code == 200
    assert login_resp.json()["tokens"]["access_token"]


def test_refresh_token_rotation_and_reuse_detection(client):
    reg = _register(client).json()
    rt1 = reg["tokens"]["refresh_token"]

    # Rotate rt1 -> rt2
    ref_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": rt1})
    assert ref_resp.status_code == 200
    rt2 = ref_resp.json()["refresh_token"]
    assert rt2 != rt1

    # Replaying rt1 triggers reuse detection and revokes rt2 family
    replay_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": rt1})
    assert replay_resp.status_code == 401
    assert replay_resp.json()["error"]["code"] == "TOKEN_REUSE_DETECTED"

    # rt2 is now also revoked
    rt2_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": rt2})
    assert rt2_resp.status_code == 401


def test_bruteforce_lockout(client):
    _register(client)

    for _ in range(5):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "alex@traceiq.dev", "password": "WrongPassword1"},
        )
        assert resp.status_code == 401

    locked_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "alex@traceiq.dev", "password": "SecurePass123"},
    )
    assert locked_resp.status_code == 429
    assert locked_resp.json()["error"]["code"] == "ACCOUNT_LOCKED"


def test_email_verification_and_password_reset_workflow(client):
    reg = _register(client).json()
    access = reg["tokens"]["access_token"]
    refresh = reg["tokens"]["refresh_token"]

    # Verification token captured in EmailService outbox
    assert len(email_service.outbox) == 1
    verify_token = email_service.outbox[0].token
    assert verify_token is not None

    confirm_resp = client.post("/api/v1/auth/verify-email/confirm", json={"token": verify_token})
    assert confirm_resp.status_code == 200
    assert confirm_resp.json()["is_verified"] is True

    # Forgot password (generic response for unknown and known emails)
    unknown_resp = client.post(
        "/api/v1/auth/forgot-password", json={"email": "nobody@traceiq.dev"}
    )
    assert unknown_resp.status_code == 200

    known_resp = client.post(
        "/api/v1/auth/forgot-password", json={"email": "alex@traceiq.dev"}
    )
    assert known_resp.status_code == 200
    assert len(email_service.outbox) == 2
    reset_token = email_service.outbox[1].token
    assert reset_token is not None

    # Reset password
    reset_resp = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "NewPassword456"},
    )
    assert reset_resp.status_code == 200

    # Previous refresh token was revoked on password reset
    old_refresh = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert old_refresh.status_code == 401

    # Old password fails, new password succeeds
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "alex@traceiq.dev", "password": "SecurePass123"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "alex@traceiq.dev", "password": "NewPassword456"},
        ).status_code
        == 200
    )

    # Profile & session check with access token
    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me_resp.status_code == 200


def test_profile_and_session_management(client):
    reg = _register(client).json()
    access = reg["tokens"]["access_token"]
    refresh = reg["tokens"]["refresh_token"]
    headers = {"Authorization": f"Bearer {access}"}

    patch_resp = client.patch(
        "/api/v1/auth/me",
        headers=headers,
        json={"full_name": "Alex M. Rivera", "job_title": "Staff SRE"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["full_name"] == "Alex M. Rivera"
    assert patch_resp.json()["job_title"] == "Staff SRE"

    sessions_resp = client.get("/api/v1/auth/sessions", headers=headers)
    assert sessions_resp.status_code == 200
    sessions = sessions_resp.json()
    assert len(sessions) == 1
    assert sessions[0]["is_current"] is True

    # Logout revokes refresh token
    logout_resp = client.post(
        "/api/v1/auth/logout",
        headers=headers,
        json={"refresh_token": refresh},
    )
    assert logout_resp.status_code == 200
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": refresh}).status_code == 401
