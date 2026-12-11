import httpx
import pytest
from fastapi.testclient import TestClient

from app.integration import idempotency, producer
from app.integration.auth import verify_token
from app.main import app

client = TestClient(app)
H = {"Authorization": "Bearer t"}


@pytest.fixture(autouse=True)
def _auth_and_fast(monkeypatch):
    app.dependency_overrides[verify_token] = lambda: {"sub": "u1"}
    monkeypatch.setattr(producer.time, "sleep", lambda s: None)
    idempotency._store.clear()
    yield
    app.dependency_overrides.clear()


def _mock(monkeypatch, handler):
    transport = httpx.MockTransport(handler)
    real = httpx.Client
    monkeypatch.setattr(producer.httpx, "Client", lambda **kw: real(transport=transport, **kw))


def test_requires_token():
    app.dependency_overrides.clear()
    assert client.get("/v1/disputes/d1").status_code == 401
    assert client.post("/v1/disputes/d1/notes", json={"note": "x"}, headers={"Idempotency-Key": "k"}).status_code == 401


def test_status(monkeypatch):
    _mock(monkeypatch, lambda r: httpx.Response(200, json={"status": "open", "secret": "x"}))
    r = client.get("/v1/disputes/d1", headers=H)
    assert r.json() == {"dispute_id": "d1", "status": "open"}
    assert r.headers["X-Correlation-ID"]


def test_not_found(monkeypatch):
    _mock(monkeypatch, lambda r: httpx.Response(404))
    assert client.get("/v1/disputes/d1", headers=H).status_code == 404


def test_retries_then_succeeds(monkeypatch):
    calls = []

    def handler(r):
        calls.append(1)
        return httpx.Response(503) if len(calls) < 3 else httpx.Response(200, json={"status": "won"})

    _mock(monkeypatch, handler)
    assert client.get("/v1/disputes/d1", headers=H).json()["status"] == "won"
    assert len(calls) == 3


def test_bounded_retries_then_502(monkeypatch):
    calls = []
    _mock(monkeypatch, lambda r: calls.append(1) or httpx.Response(500))
    assert client.get("/v1/disputes/d1", headers=H).status_code == 502
    assert len(calls) == 3


def test_note_idempotent(monkeypatch):
    calls = []
    _mock(monkeypatch, lambda r: calls.append(r.headers["Idempotency-Key"]) or httpx.Response(201, json={}))
    h = {**H, "Idempotency-Key": "k1"}
    a = client.post("/v1/disputes/d1/notes", json={"note": "hi"}, headers=h)
    b = client.post("/v1/disputes/d1/notes", json={"note": "hi"}, headers=h)
    assert a.status_code == 201 and a.content == b.content
    assert calls == ["k1"]


def test_note_requires_key():
    assert client.post("/v1/disputes/d1/notes", json={"note": "hi"}, headers=H).status_code == 422
