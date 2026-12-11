"""The dispute status service."""

import time

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from .integration import client
from .integration.auth import verify_token
from .integration.correlation import CorrelationIdMiddleware, get_logger
from .integration.settings import load

app = FastAPI(title="Dispute status", version="1.0.0")
app.add_middleware(CorrelationIdMiddleware)

# Idempotency-Key -> (stored_at, (dispute_id, note), response). In-memory store; see config.
_replays: dict[str, tuple[float, tuple[str, str], dict]] = {}


class NoteRequest(BaseModel):
    note: str = Field(min_length=1, max_length=1000)


def _deliver(dispute_id: str, note: str, key: str) -> None:
    """Forward the note upstream (bounded retries live in the client); failures are logged."""
    try:
        client.add_note(dispute_id, note, key)
    except HTTPException as e:
        get_logger().error("note delivery failed class=%s status=%s", "upstream", e.status_code)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/v1/disputes/{dispute_id}", dependencies=[Depends(verify_token)])
def get_dispute_status(dispute_id: str) -> dict:
    d = client.get_dispute(dispute_id)
    return {"id": d.get("id", dispute_id), "status": d.get("status")}


@app.post("/v1/disputes/{dispute_id}/notes", status_code=202, dependencies=[Depends(verify_token)])
def add_dispute_note(dispute_id: str, body: NoteRequest, background: BackgroundTasks,
                     idempotency_key: str | None = Header(default=None)) -> dict:
    if not idempotency_key:
        raise HTTPException(400, "Idempotency-Key header is required")
    ttl = load()["idempotency"]["ttl_seconds"]
    now = time.time()
    for k in [k for k, v in _replays.items() if now - v[0] > ttl]:
        del _replays[k]
    hit = _replays.get(idempotency_key)
    if hit:
        if hit[1] != (dispute_id, body.note):
            raise HTTPException(422, "Idempotency-Key reused with a different request")
        return hit[2]
    background.add_task(_deliver, dispute_id, body.note, idempotency_key)
    resp = {"dispute_id": dispute_id, "status": "accepted"}
    _replays[idempotency_key] = (now, (dispute_id, body.note), resp)
    return resp
