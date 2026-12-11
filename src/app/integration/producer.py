"""Client for the payment processing platform's disputes API: timeout, bounded retries."""

import os
import time

import httpx
from fastapi import HTTPException

from . import settings
from .logging import HEADER, correlation_id, log


def _call(method: str, path: str, *, json=None, idempotency_key: str | None = None) -> httpx.Response:
    cfg = settings.load()["outbound"]
    headers = {HEADER: correlation_id.get(), "Authorization": f"Bearer {os.environ.get(cfg['api_key_env'], '')}"}
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    attempts = cfg["retry"]["max_attempts"]
    for attempt in range(1, attempts + 1):
        try:
            with httpx.Client(timeout=cfg["timeout_seconds"]) as client:
                response = client.request(method, cfg["base_url"] + path, json=json, headers=headers)
            if response.status_code < 500:
                return response
            failure = "producer_5xx"
        except httpx.TimeoutException:
            failure = "producer_timeout"
        except httpx.HTTPError:
            failure = "producer_unreachable"
        log.warning("producer call failed (attempt %s/%s)", attempt, attempts, extra={"failure_class": failure})
        if attempt < attempts:
            time.sleep(cfg["retry"]["backoff_seconds"] * attempt)
    raise HTTPException(502, "payment platform unavailable")


def get_dispute(dispute_id: str) -> dict:
    response = _call("GET", f"/{dispute_id}")
    if response.status_code == 404:
        raise HTTPException(404, "dispute not found")
    if response.status_code != 200:
        raise HTTPException(502, "unexpected response from payment platform")
    body = response.json()
    return {"dispute_id": dispute_id, "status": body.get("status")}


def add_note(dispute_id: str, note: str, idempotency_key: str) -> dict:
    # The key is forwarded, so retrying this POST cannot create a duplicate note.
    response = _call("POST", f"/{dispute_id}/notes", json={"note": note}, idempotency_key=idempotency_key)
    if response.status_code == 404:
        raise HTTPException(404, "dispute not found")
    if response.status_code not in (200, 201):
        raise HTTPException(502, "unexpected response from payment platform")
    return {"dispute_id": dispute_id, "note": note, "recorded": True}
