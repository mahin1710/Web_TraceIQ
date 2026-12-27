from fastapi.testclient import TestClient

from app.api.v1 import health as health_module
from app.core.exceptions import AppException
from app.main import app


client = TestClient(app)


def test_health_reports_ok_when_dependencies_up(monkeypatch):
    monkeypatch.setattr(health_module, "check_database_health", lambda: {"status": "up"})
    monkeypatch.setattr(health_module, "check_redis_health", lambda: {"status": "up"})

    for path in ("/health", "/api/v1/health"):
        resp = client.get(path)
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["service"] == "TraceIQ"
        assert body["dependencies"]["database"]["status"] == "up"
        assert body["dependencies"]["redis"]["status"] == "up"
        assert "X-Request-ID" in resp.headers


def test_health_reports_degraded_503_when_dependency_down(monkeypatch):
    monkeypatch.setattr(
        health_module,
        "check_database_health",
        lambda: {"status": "down", "error": "connection refused"},
    )
    monkeypatch.setattr(health_module, "check_redis_health", lambda: {"status": "up"})

    resp = client.get("/api/v1/health")
    assert resp.status_code == 503
    body = resp.json()
    assert body["status"] == "degraded"
    assert body["dependencies"]["database"]["status"] == "down"


def test_centralized_exception_envelope():
    @app.get("/_test/app-error")
    async def raise_app_error():
        raise AppException(code="TEST_ERROR", message="Simulated failure", status_code=418)

    resp = client.get("/_test/app-error")
    assert resp.status_code == 418
    body = resp.json()
    assert body["error"]["code"] == "TEST_ERROR"
    assert body["error"]["message"] == "Simulated failure"
    assert body["error"]["request_id"] is not None
