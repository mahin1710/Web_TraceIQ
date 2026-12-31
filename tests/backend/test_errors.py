import sys
import traceback
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.email import email_service
from app.core.rate_limit import rate_limiter
from app.main import app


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


def _setup_project_and_key(client: TestClient, email: str, org_name: str):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123", "full_name": "Dev"},
    ).json()
    headers = {"Authorization": f"Bearer {reg['tokens']['access_token']}"}
    org_id = client.post("/api/v1/orgs", headers=headers, json={"name": org_name}).json()["id"]
    proj = client.post(
        f"/api/v1/orgs/{org_id}/projects",
        headers=headers,
        json={"name": "Checkout API", "platform": "fastapi"},
    ).json()
    prod_env = next(e for e in proj["environments"] if e["name"] == "production")
    key_res = client.post(
        f"/api/v1/projects/{proj['id']}/api-keys",
        headers=headers,
        json={"name": "Ingest Key", "environment_id": prod_env["id"]},
    ).json()
    return headers, proj["id"], key_res["raw_key"], key_res["api_key"]["id"]


def _sample_app_divide_order(order_id: int) -> float:
    return 100.0 / 0  # raises real ZeroDivisionError


def test_real_exception_ingestion_grouping_redaction_and_status(client):
    headers, project_id, raw_key, key_id = _setup_project_and_key(
        client, "err@traceiq.dev", "Error Org"
    )

    # Generate an actual exception in a sample application function
    captured_frames = []
    exc_type = ""
    exc_msg = ""
    try:
        _sample_app_divide_order(101)
    except ZeroDivisionError as exc:
        exc_type = type(exc).__name__
        exc_msg = f"Order 101 failed: {exc}"
        tb = traceback.extract_tb(sys.exc_info()[2])
        for frame in tb:
            captured_frames.append(
                {
                    "file_name": frame.filename,
                    "function_name": frame.name,
                    "line_number": frame.lineno,
                    "code_context": frame.line,
                }
            )

    event_id_1 = uuid.uuid4().hex
    ingest_payload = {
        "event_id": event_id_1,
        "exception_type": exc_type,
        "message": exc_msg,
        "level": "error",
        "stack_trace": captured_frames,
        "environment": "production",
        "release": "v1.4.2",
        "request_url": "https://api.example.com/v1/orders/101/charge",
        "http_method": "post",
        "trace_id": "trace_abc123",
        "user_identifier": "usr_42",
        "request_context": {
            "headers": {
                "Authorization": "Bearer super-secret-jwt",
                "X-Custom": "safe-value",
            },
            "body": {"password": "my-plaintext-password", "amount": 50},
        },
        "tags": {"service": "checkout", "api_token": "secret_tok_123"},
    }

    resp1 = client.post(
        "/api/v1/ingest/errors",
        headers={"X-TraceIQ-Key": raw_key},
        json=ingest_payload,
    )
    assert resp1.status_code == 202
    assert resp1.json()["event_id"] == event_id_1

    # Duplicate event_id should be deduplicated
    dup_resp = client.post(
        "/api/v1/ingest/errors",
        headers={"X-TraceIQ-Key": raw_key},
        json=ingest_payload,
    )
    assert dup_resp.status_code == 202

    # Second occurrence with different order ID (202) should group into the same ErrorGroup
    ingest_payload_2 = dict(ingest_payload)
    ingest_payload_2["event_id"] = uuid.uuid4().hex
    ingest_payload_2["message"] = "Order 202 failed: float division by zero"
    resp2 = client.post(
        "/api/v1/ingest/errors",
        headers={"X-TraceIQ-Key": raw_key},
        json=ingest_payload_2,
    )
    assert resp2.status_code == 202

    # Verify overview & grouped list
    overview = client.get(f"/api/v1/projects/{project_id}/errors/overview", headers=headers).json()
    assert overview["total_groups"] == 1
    assert overview["unresolved_count"] == 1
    assert overview["total_events"] == 2

    list_resp = client.get(
        f"/api/v1/projects/{project_id}/errors?q=ZeroDivisionError&environment=production",
        headers=headers,
    ).json()
    assert list_resp["total"] == 1
    group = list_resp["items"][0]
    assert group["event_count"] == 2
    assert group["status"] == "unresolved"
    group_id = group["id"]

    # Verify Error Detail & Sensitive Redaction
    detail = client.get(
        f"/api/v1/projects/{project_id}/errors/{group_id}", headers=headers
    ).json()
    latest = detail["latest_event"]
    assert latest["trace_id"] == "trace_abc123"
    assert latest["release"] == "v1.4.2"
    assert latest["request_context"]["headers"]["Authorization"] == "[REDACTED]"
    assert latest["request_context"]["headers"]["X-Custom"] == "safe-value"
    assert latest["request_context"]["body"]["password"] == "[REDACTED]"
    assert latest["tags"]["api_token"] == "[REDACTED]"
    assert len(latest["stack_trace"]) >= 1

    # Status management: resolve -> ignore -> reopen on new event
    res_patch = client.patch(
        f"/api/v1/projects/{project_id}/errors/{group_id}",
        headers=headers,
        json={"status": "resolved"},
    )
    assert res_patch.status_code == 200
    assert res_patch.json()["status"] == "resolved"

    # New occurrence reopens a resolved group
    ingest_payload_3 = dict(ingest_payload)
    ingest_payload_3["event_id"] = uuid.uuid4().hex
    client.post("/api/v1/ingest/errors", headers={"X-TraceIQ-Key": raw_key}, json=ingest_payload_3)
    after_reopen = client.get(
        f"/api/v1/projects/{project_id}/errors/{group_id}", headers=headers
    ).json()
    assert after_reopen["group"]["status"] == "unresolved"
    assert after_reopen["group"]["event_count"] == 3


def test_ingestion_payload_limit_revoked_key_and_cross_tenant_rejection(client):
    headers_a, proj_a, raw_key_a, key_id_a = _setup_project_and_key(
        client, "a@err.dev", "Org A"
    )
    headers_b, _proj_b, _key_b, _ = _setup_project_and_key(client, "b@err.dev", "Org B")

    # Oversized payload (> 256 KB) rejected with 413
    oversized = {
        "exception_type": "MemoryError",
        "message": "x" * (260 * 1024),
    }
    resp_413 = client.post(
        "/api/v1/ingest/errors",
        headers={"X-TraceIQ-Key": raw_key_a},
        json=oversized,
    )
    assert resp_413.status_code == 413

    # Cross-tenant error query rejected with 403
    assert (
        client.get(f"/api/v1/projects/{proj_a}/errors", headers=headers_b).status_code == 403
    )
    assert (
        client.get(f"/api/v1/projects/{proj_a}/errors/overview", headers=headers_b).status_code
        == 403
    )

    # Revoke API key -> ingestion rejected with 401
    client.post(f"/api/v1/projects/{proj_a}/api-keys/{key_id_a}/revoke", headers=headers_a)
    resp_401 = client.post(
        "/api/v1/ingest/errors",
        headers={"X-TraceIQ-Key": raw_key_a},
        json={"exception_type": "ValueError", "message": "bad"},
    )
    assert resp_401.status_code == 401
