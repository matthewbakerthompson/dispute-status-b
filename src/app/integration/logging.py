"""Structured JSON logging that carries interface_id and correlation_id, plus the middleware."""

import json
import logging
import uuid
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware

from . import settings

HEADER = "X-Correlation-ID"
correlation_id: ContextVar[str] = ContextVar("correlation_id", default="-")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "level": record.levelname,
            "message": record.getMessage(),
            "interface_id": settings.interface_id(),
            "correlation_id": correlation_id.get(),
        }
        if failure := getattr(record, "failure_class", None):
            entry["failure_class"] = failure
        return json.dumps(entry)


def get_logger() -> logging.Logger:
    logger = logging.getLogger(settings.load().get("logging", {}).get("logger", "integration"))
    # Replace any handler left by an earlier import so the formatter is always this module's.
    logger.handlers.clear()
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger


log = get_logger()


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        cid = request.headers.get(HEADER) or str(uuid.uuid4())
        token = correlation_id.set(cid)
        try:
            log.info("%s %s", request.method, request.url.path)
            response = await call_next(request)
            log.info("%s %s -> %s", request.method, request.url.path, response.status_code)
        finally:
            correlation_id.reset(token)
        response.headers[HEADER] = cid
        return response
