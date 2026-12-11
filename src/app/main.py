"""The dispute status service."""

import re

from fastapi import Depends, FastAPI, Header, HTTPException, Path
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.integration import idempotency, payments
from app.integration.auth import verify_token
from app.integration.logging import get_logger
from app.integration.middleware import CorrelationIdMiddleware

app = FastAPI(title="Dispute status", version="1.0.0")
app.add_middleware(CorrelationIdMiddleware)
get_logger()

DISPUTE_ID = Path(pattern=r"^[A-Za-z0-9_-]{1,64}$")


class NoteRequest(BaseModel):
    note: str = Field(min_length=1, max_length=1000)


@app.exception_handler(payments.UpstreamError)
def upstream_error(_, exc: payments.UpstreamError) -> JSONResponse:
    get_logger().error("upstream failure", extra={"failure_class": exc.failure_class})
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/v1/disputes/{dispute_id}")
def get_dispute(
    dispute_id: str = DISPUTE_ID,
    claims: dict = Depends(verify_token),
    x_correlation_id: str | None = Header(default=None),
) -> dict:
    dispute = payments.get_dispute(dispute_id)
    if dispute is None:
        raise HTTPException(404, "dispute not found")
    return {"dispute_id": dispute_id, "status": dispute.get("status")}


@app.post("/v1/disputes/{dispute_id}/notes", status_code=201)
def add_note(
    body: NoteRequest,
    dispute_id: str = DISPUTE_ID,
    claims: dict = Depends(verify_token),
    idempotency_key: str | None = Header(default=None),
    x_correlation_id: str | None = Header(default=None),
) -> JSONResponse:
    if not idempotency_key or not re.fullmatch(r"[\x21-\x7e]{1,128}", idempotency_key):
        raise HTTPException(400, "Idempotency-Key header is required")
    scope = (str(claims.get("sub", "")), dispute_id, idempotency_key)
    fingerprint = idempotency.store.fingerprint(body.note)
    seen = idempotency.store.get(scope, fingerprint)
    if seen is not None:
        status, stored, same = seen
        if not same:
            raise HTTPException(422, "Idempotency-Key was already used with a different request")
        return JSONResponse(stored, status_code=status)
    if not payments.add_note(dispute_id, body.note, idempotency_key):
        raise HTTPException(404, "dispute not found")
    result = {"dispute_id": dispute_id, "note_added": True}
    idempotency.store.put(scope, fingerprint, 201, result)
    return JSONResponse(result, status_code=201)
