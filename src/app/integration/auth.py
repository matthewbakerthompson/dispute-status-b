"""OAuth2 bearer authentication. Tokens are validated by the enterprise IdP (introspection)."""

import os

import httpx
from fastapi import HTTPException, Request
from fastapi.security.utils import get_authorization_scheme_param

from .settings import load


def _introspect(token: str) -> bool:
    url = os.environ.get("IDP_INTROSPECTION_URL")
    if not url:
        return False  # fail closed when the IdP is not configured
    timeout = load()["outbound"]["timeout_seconds"]
    try:
        r = httpx.post(url, data={"token": token}, timeout=timeout)
        return r.status_code == 200 and bool(r.json().get("active"))
    except (httpx.HTTPError, ValueError):
        return False


def verify_token(request: Request) -> str:
    scheme, token = get_authorization_scheme_param(request.headers.get("Authorization"))
    if scheme.lower() != "bearer" or not token or not _introspect(token):
        raise HTTPException(status_code=401, detail="Invalid or missing token",
                            headers={"WWW-Authenticate": "Bearer"})
    return token
