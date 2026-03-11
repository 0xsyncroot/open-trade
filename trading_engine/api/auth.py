"""FastAPI authentication dependency using JWT verification."""

import os

import structlog
from fastapi import Depends, HTTPException, WebSocket, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from trading_engine.security.jwt_verifier import (
    JWTVerificationError,
    UserPayload,
    verify_token,
)

logger = structlog.get_logger(__name__)

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> UserPayload:
    """Extract and verify JWT from Authorization header.

    Usage in route:
        @router.get("/protected")
        async def protected(user: UserPayload = Depends(get_current_user)):
            ...
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return verify_token(credentials.credentials)
    except JWTVerificationError as exc:
        logger.warning("auth_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> UserPayload | None:
    """Same as get_current_user but returns None instead of 401.

    Useful for endpoints that work for both authenticated and anonymous users.
    """
    if credentials is None:
        return None
    try:
        return verify_token(credentials.credentials)
    except JWTVerificationError:
        return None


async def verify_ws_token(websocket: WebSocket) -> UserPayload | None:
    """Extract and verify JWT from WebSocket query parameter.

    Returns UserPayload if valid, None if auth is disabled (no JWT_SECRET configured).
    Closes the WebSocket with 4001 if token is invalid.
    """
    jwt_secret = os.getenv("JWT_SECRET", "")
    if not jwt_secret:
        # Auth not configured (dev mode) - allow connection
        return None

    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=4001, reason="Missing auth token")
        return None

    try:
        return verify_token(token)
    except JWTVerificationError as exc:
        logger.warning("ws_auth_failed", error=str(exc))
        await websocket.close(code=4001, reason="Invalid auth token")
        return None
