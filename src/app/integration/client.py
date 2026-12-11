"""Client for the payment processing platform disputes endpoint."""

import os
import time

import httpx
from fastapi import HTTPException

from .correlation import HEADER, correlation_id, get_logger
from .settings import load


def _request(method: str, path: str = "", extra_headers: dict | None = None, **kwargs) -> httpx.Response:
    cfg = load()["outbound"]
    key = os.environ.get(cfg["api_key_env"])
    if not key:
        get_logger().error("upstream failure class=config missing api key")
        raise HTTPException(502, "Upstream not configured")
    headers = {"Authorization": f"Bearer {key}", HEADER: correlation_id.get(), **(extra_headers or {})}
    attempts = max(1, min(5, cfg["retry"]["max_attempts"]))
    for n in range(1, attempts + 1):
        try:
            r = httpx.request(method, cfg["base_url"] + path, headers=headers,
                              timeout=cfg["timeout_seconds"], **kwargs)
            if r.status_code < 500:
                return r
            reason = f"status_{r.status_code}"
        except httpx.HTTPError as e:
            reason = type(e).__name__
        get_logger().warning("upstream failure class=%s attempt=%d", reason, n)
        if n < attempts:
            time.sleep(cfg["retry"]["backoff_seconds"] * n)
    raise HTTPException(502, "Upstream unavailable")


def get_dispute(dispute_id: str) -> dict:
    r = _request("GET", f"/{dispute_id}")
    if r.status_code == 404:
        raise HTTPException(404, "Dispute not found")
    if r.status_code >= 400:
        raise HTTPException(502, "Upstream error")
    return r.json()


def add_note(dispute_id: str, note: str, idempotency_key: str) -> None:
    r = _request("POST", f"/{dispute_id}/notes", json={"note": note},
                 extra_headers={"Idempotency-Key": idempotency_key})
    if r.status_code == 404:
        raise HTTPException(404, "Dispute not found")
    if r.status_code >= 400:
        raise HTTPException(502, "Upstream error")
