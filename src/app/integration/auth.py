"""OAuth2 bearer authentication. Fails closed: without a validated token the call is rejected."""

import os

import httpx
from fastapi import HTTPException, Request

from . import settings

_UNAUTHORIZED = HTTPException(401, "invalid or missing token", headers={"WWW-Authenticate": "Bearer"})


def verify_token(request: Request) -> dict:
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise _UNAUTHORIZED
    url = os.environ.get(settings.load().get("auth", {}).get("introspection_url_env", "IDP_INTROSPECTION_URL"))
    if not url:
        raise HTTPException(503, "token validation is not configured")
    try:
        response = httpx.post(url, data={"token": token}, timeout=settings.load()["outbound"]["timeout_seconds"])
        claims = response.json() if response.status_code == 200 else {}
    except (httpx.HTTPError, ValueError):
        raise HTTPException(503, "identity provider unavailable") from None
    if not claims.get("active"):
        raise _UNAUTHORIZED
    return claims
