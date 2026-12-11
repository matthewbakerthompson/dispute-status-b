"""In-memory replay store for POSTs, keyed by operation and Idempotency-Key."""

import threading
import time

from . import settings

_lock = threading.Lock()
_store: dict[tuple, tuple[float, dict]] = {}


def replay_or_run(scope: tuple, key: str, run) -> dict:
    ttl = settings.load()["idempotency"]["ttl_seconds"]
    now = time.monotonic()
    with _lock:
        for k in [k for k, (t, _) in _store.items() if now - t > ttl]:
            del _store[k]
        hit = _store.get((scope, key))
        if hit:
            return hit[1]
        result = run()
        _store[(scope, key)] = (now, result)
        return result
