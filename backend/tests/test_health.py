"""Phase 0 smoke test: the health endpoint responds and the app boots."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_ok():
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["service"] == "procurehub-api"
    assert "version" in body
    assert "aiEnabled" in body
