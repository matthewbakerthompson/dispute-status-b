"""Structured JSON logs that carry the interface id and the request's correlation id."""

import contextvars
import json
import logging
import sys

from . import settings

correlation_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("correlation_id", default="-")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": self.formatTime(record),
            "level": record.levelname,
            "message": record.getMessage(),
            "interface_id": settings.interface_id(),
            "correlation_id": correlation_id_var.get(),
        }
        for key in ("failure_class", "status", "method", "path"):
            if hasattr(record, key):
                entry[key] = getattr(record, key)
        return json.dumps(entry)


def get_logger() -> logging.Logger:
    name = settings.load().get("logging", {}).get("logger", "integration")
    logger = logging.getLogger(name)
    if not any(isinstance(h.formatter, JsonFormatter) for h in logger.handlers):
        # Replace handlers from an earlier import of this module (e.g. on app reload) so the
        # formatter always reads the live correlation-id context variable.
        for old in [h for h in logger.handlers if type(h.formatter).__name__ == "JsonFormatter"]:
            logger.removeHandler(old)
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger
