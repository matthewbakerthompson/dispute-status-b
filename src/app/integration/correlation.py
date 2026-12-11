import contextvars
import json
import logging
import uuid

from starlette.middleware.base import BaseHTTPMiddleware

from .settings import load

HEADER = "X-Correlation-ID"
correlation_id: contextvars.ContextVar[str] = contextvars.ContextVar("correlation_id", default="-")
INTERFACE_ID = load()["interface_id"]


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps({
            "level": record.levelname,
            "message": record.getMessage(),
            "interface_id": getattr(record, "interface_id", INTERFACE_ID),
            "correlation_id": getattr(record, "correlation_id", correlation_id.get()),
        })


class CorrelationFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.interface_id = INTERFACE_ID
        record.correlation_id = correlation_id.get()
        return True


def get_logger() -> logging.Logger:
    logger = logging.getLogger(load().get("logging", {}).get("logger", "integration"))
    if not any(isinstance(f, CorrelationFilter) for f in logger.filters):
        logger.addFilter(CorrelationFilter())
    if not logger.handlers:
        h = logging.StreamHandler()
        h.setFormatter(JsonFormatter())
        logger.addHandler(h)
        logger.setLevel(logging.INFO)
    return logger


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        cid = request.headers.get(HEADER) or str(uuid.uuid4())
        token = correlation_id.set(cid)
        try:
            get_logger().info("request %s %s", request.method, request.url.path)
            response = await call_next(request)
        finally:
            correlation_id.reset(token)
        response.headers[HEADER] = cid
        return response
