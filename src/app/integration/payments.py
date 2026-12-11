"""Client for the payment processing platform's disputes endpoint.

Every call sets a timeout; failures that are safe to repeat are retried a bounded number of
times (config outbound.retry.max_attempts). POSTs forward the caller's Idempotency-Key so a
retry cannot add the note twice. The API credential comes from PAYMENTS_API_KEY.
"""

import os
import time

import httpx

from . import settings
from .logging import correlation_id_var, get_logger


class UpstreamError(Exception):
    def __init__(self, status_code: int, detail: str, failure_class: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.failure_class = failure_class


def _call(method: str, suffix: str, idempotency_key: str | None = None, json: dict | None = None) -> httpx.Response:
    cfg = settings.load()["outbound"]
    attempts = int(cfg["retry"]["max_attempts"])
    backoff = float(cfg["retry"]["backoff_seconds"])
    timeout = float(cfg["timeout_seconds"])
    api_key = os.environ.get("PAYMENTS_API_KEY")
    if not api_key:
        get_logger().error("PAYMENTS_API_KEY is not set", extra={"failure_class": "config"})
        raise UpstreamError(503, "payment platform credentials not configured", "config")
    headers = {"Authorization": f"Bearer {api_key}", "X-Correlation-ID": correlation_id_var.get()}
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    url = cfg["base_url"].rstrip("/") + suffix
    log = get_logger()
    failure = UpstreamError(502, "payment platform unavailable", "upstream_error")
    for attempt in range(1, attempts + 1):
        try:
            with httpx.Client(timeout=timeout) as client:
                response = client.request(method, url, headers=headers, json=json)
            if response.status_code < 500:
                return response
            failure = UpstreamError(502, "payment platform error", "upstream_5xx")
        except httpx.TimeoutException:
            failure = UpstreamError(504, "payment platform timed out", "upstream_timeout")
        except httpx.HTTPError:
            failure = UpstreamError(502, "payment platform unreachable", "upstream_unreachable")
        log.warning("upstream call failed", extra={"failure_class": failure.failure_class})
        if attempt < attempts:
            time.sleep(backoff * attempt)
    raise failure


def get_dispute(dispute_id: str) -> dict | None:
    response = _call("GET", f"/{dispute_id}")
    if response.status_code == 404:
        return None
    if response.status_code != 200:
        raise UpstreamError(502, "unexpected response from payment platform", "upstream_unexpected")
    return response.json()


def add_note(dispute_id: str, note: str, idempotency_key: str) -> bool:
    """Returns False if the dispute does not exist."""
    response = _call("POST", f"/{dispute_id}/notes", idempotency_key, {"note": note})
    if response.status_code == 404:
        return False
    if not 200 <= response.status_code < 300:
        raise UpstreamError(502, "unexpected response from payment platform", "upstream_unexpected")
    return True
