import httpx
import pytest
from fastapi.testclient import TestClient

from app.integration import idempotency, payments
from app.integration.auth import verify_token
from app.main import app

client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    monkeypatch.setenv("PAYMENTS_API_KEY", "test-key")
    monkeypatch.setattr(payments.time, "sleep", lambda _: None)
    idempotency.store._items.clear()
    app.dependency_overrides[verify_token] = lambda: {"sub": "user-1", "active": True}
    yield
    app.dependency_overrides.clear()


def upstream(monkeypatch, handler):
    transport = httpx.MockTransport(handler)
    real = httpx.Client
    monkeypatch.setattr(payments.httpx, "Client", lambda **kw: real(transport=transport, **kw))


def test_requires_token():
    app.dependency_overrides.clear()
    assert client.get("/v1/disputes/d1").status_code == 401
    assert client.post("/v1/disputes/d1/notes", json={"note": "x"}, headers={"Idempotency-Key": "k"}).status_code == 401


def test_get_status(monkeypatch):
    seen = {}

    def handler(request):
        seen["auth"] = request.headers["authorization"]
        seen["url"] = str(request.url)
        return httpx.Response(200, json={"status": "under_review", "card": "secret"})

    upstream(monkeypatch, handler)
    r = client.get("/v1/disputes/d1", headers={"X-Correlation-ID": "abc"})
    assert r.json() == {"dispute_id": "d1", "status": "under_review"}
    assert r.headers["X-Correlation-ID"] == "abc"
    assert seen["url"] == "https://payments.internal.example/v2/disputes/d1"
    assert seen["auth"] == "Bearer test-key"


def test_not_found(monkeypatch):
    upstream(monkeypatch, lambda req: httpx.Response(404))
    assert client.get("/v1/disputes/d1").status_code == 404


def test_bad_id():
    assert client.get("/v1/disputes/a.b").status_code == 422


def test_retries_then_502(monkeypatch):
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(503)

    upstream(monkeypatch, handler)
    assert client.get("/v1/disputes/d1").status_code == 502
    assert len(calls) == 3


def test_timeout_504(monkeypatch):
    def handler(request):
        raise httpx.ReadTimeout("slow")

    upstream(monkeypatch, handler)
    assert client.get("/v1/disputes/d1").status_code == 504


def test_missing_api_key(monkeypatch):
    monkeypatch.delenv("PAYMENTS_API_KEY")
    assert client.get("/v1/disputes/d1").status_code == 503


def test_note_requires_idempotency_key():
    assert client.post("/v1/disputes/d1/notes", json={"note": "hi"}).status_code == 400


def test_note_replay(monkeypatch):
    calls = []

    def handler(request):
        calls.append(request.headers["idempotency-key"])
        return httpx.Response(201)

    upstream(monkeypatch, handler)
    h = {"Idempotency-Key": "k1"}
    a = client.post("/v1/disputes/d1/notes", json={"note": "hi"}, headers=h)
    b = client.post("/v1/disputes/d1/notes", json={"note": "hi"}, headers=h)
    assert a.status_code == b.status_code == 201 and a.json() == b.json()
    assert calls == ["k1"]
    assert client.post("/v1/disputes/d1/notes", json={"note": "other"}, headers=h).status_code == 422


def test_note_validation():
    h = {"Idempotency-Key": "k"}
    assert client.post("/v1/disputes/d1/notes", json={"note": ""}, headers=h).status_code == 422
