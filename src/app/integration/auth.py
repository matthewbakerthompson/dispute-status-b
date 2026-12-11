"""OAuth2 bearer-token authentication (claim: authn_authz_model oauth2).

Tokens are validated with the enterprise IdP's introspection endpoint, configured through
environment variables (OAUTH_INTROSPECTION_URL, and optionally OAUTH_CLIENT_ID /
OAUTH_CLIENT_SECRET). If it is not configured the service fails closed.
"""

import os

import httpx
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .logging import get_logger

_bearer = HTTPBearer(auto_error=False)


def verify_token(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> dict:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="missing bearer token", headers={"WWW-Authenticate": "Bearer"})
    url = os.environ.get("OAUTH_INTROSPECTION_URL")
    if not url:
        get_logger().error("token validation is not configured", extra={"failure_class": "auth_config"})
        raise HTTPException(status_code=503, detail="authentication unavailable")
    auth = None
    if os.environ.get("OAUTH_CLIENT_ID"):
        auth = (os.environ["OAUTH_CLIENT_ID"], os.environ.get("OAUTH_CLIENT_SECRET", ""))
    try:
        response = httpx.post(url, data={"token": credentials.credentials}, auth=auth, timeout=2)
        response.raise_for_status()
        claims = response.json()
    except (httpx.HTTPError, ValueError):
        get_logger().error("token introspection failed", extra={"failure_class": "idp_unavailable"})
        raise HTTPException(status_code=503, detail="authentication unavailable")
    if not claims.get("active"):
        raise HTTPException(status_code=401, detail="invalid token", headers={"WWW-Authenticate": "Bearer"})
    return claims
