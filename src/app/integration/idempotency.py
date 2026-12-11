"""In-process Idempotency-Key store: the first response is replayed for the TTL (24h)."""

import hashlib
import threading
import time

from . import settings


class IdempotencyStore:
    def __init__(self) -> None:
        self._items: dict[tuple, tuple[float, str, int, dict]] = {}
        self._lock = threading.Lock()

    @staticmethod
    def fingerprint(*parts: str) -> str:
        return hashlib.sha256("\x00".join(parts).encode()).hexdigest()

    def get(self, scope: tuple, fingerprint: str):
        """Returns None, or (status, body, same_request)."""
        with self._lock:
            entry = self._items.get(scope)
            if entry is None:
                return None
            expires, stored_fp, status, body = entry
            if expires < time.monotonic():
                del self._items[scope]
                return None
            return status, body, stored_fp == fingerprint

    def put(self, scope: tuple, fingerprint: str, status: int, body: dict) -> None:
        ttl = settings.load()["idempotency"]["ttl_seconds"]
        with self._lock:
            self._items[scope] = (time.monotonic() + ttl, fingerprint, status, body)


store = IdempotencyStore()
