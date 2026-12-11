import pytest
from fastapi.testclient import TestClient

from app.integration import client as upstream
from app.integration.auth import verify_token
from app.main import _replays, app

c = TestClient(app)


@pytest.fixture(autouse=True)
def authed():
    app.dependency_overrides[verify_token] = lambda: "t"
    _replays.clear()
    yield
    app.dependency_overrides.clear()


def test_requires_token():
    app.dependency_overrides.clear()
    assert c.get("/v1/disputes/d1").status_code == 401
    assert c.post("/v1/disputes/d1/notes", json={"note": "x"}, headers={"Idempotency-Key": "k"}).status_code == 401


def test_get_status(monkeypatch):
    monkeypatch.setattr(upstream, "get_dispute", lambda i: {"id": i, "status": "open", "pan": "secret"})
    r = c.get("/v1/disputes/d1")
    assert r.json() == {"id": "d1", "status": "open"}


def test_note_requires_key():
    assert c.post("/v1/disputes/d1/notes", json={"note": "x"}).status_code == 400


def test_note_replay_delivers_once(monkeypatch):
    sent = []
    monkeypatch.setattr(upstream, "add_note", lambda *a: sent.append(a))
    h = {"Idempotency-Key": "k1"}
    r1 = c.post("/v1/disputes/d1/notes", json={"note": "hi"}, headers=h)
    r2 = c.post("/v1/disputes/d1/notes", json={"note": "hi"}, headers=h)
    assert r1.status_code == 202 and r1.json() == r2.json()
    assert len(sent) == 1
    assert c.post("/v1/disputes/d1/notes", json={"note": "other"}, headers=h).status_code == 422


def test_correlation_echo():
    assert c.get("/health", headers={"X-Correlation-ID": "abc"}).headers["X-Correlation-ID"] == "abc"
