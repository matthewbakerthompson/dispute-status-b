"""The dispute status service."""

from fastapi import Depends, FastAPI, Header
from pydantic import BaseModel, Field

from .integration import idempotency, producer
from .integration.auth import verify_token
from .integration.logging import CorrelationIdMiddleware

app = FastAPI(title="Dispute status", version="1.0.0")
app.add_middleware(CorrelationIdMiddleware)


class NoteIn(BaseModel):
    note: str = Field(min_length=1, max_length=2000)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/v1/disputes/{dispute_id}")
def get_dispute_status(dispute_id: str, claims: dict = Depends(verify_token)) -> dict:
    return producer.get_dispute(dispute_id)


@app.post("/v1/disputes/{dispute_id}/notes", status_code=201)
def add_dispute_note(
    dispute_id: str,
    body: NoteIn,
    idempotency_key: str = Header(min_length=1, alias="Idempotency-Key"),
    claims: dict = Depends(verify_token),
) -> dict:
    return idempotency.replay_or_run(
        ("note", dispute_id, claims.get("sub")), idempotency_key,
        lambda: producer.add_note(dispute_id, body.note, idempotency_key),
    )
