"""Correlation ID propagation: accept or create X-Correlation-ID, echo it, log each request."""

import uuid

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .logging import correlation_id_var, get_logger

HEADER = "X-Correlation-ID"


class CorrelationIdMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        correlation_id = Headers(scope=scope).get(HEADER) or str(uuid.uuid4())
        token = correlation_id_var.set(correlation_id)
        status = 500

        async def send_with_header(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)[HEADER] = correlation_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_header)
        finally:
            get_logger().info(
                "request handled",
                extra={"method": scope["method"], "path": scope["route"].path if "route" in scope else scope["path"], "status": status},
            )
            correlation_id_var.reset(token)
