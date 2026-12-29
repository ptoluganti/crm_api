import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Request
from fastapi.security import HTTPBearer

from app.errors import error_response
from app.models.responses import ApiResponse

# Endpoints that do not require a token.
PUBLIC_PATHS = {"/healthz/", "/healthz/ready", "/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"}
READ_METHODS = {"GET", "HEAD", "OPTIONS"}
ALGORITHM = "HS256"

# The middleware below enforces authentication. Middleware is invisible to
# OpenAPI, so protected routers also declare this scheme (auto_error=False: it
# never rejects anything) to show the lock icons and the "Authorize" button.
bearer_scheme = HTTPBearer(
    auto_error=False,
    description="JWT signed with JWT_SECRET. Role `reader` may call GET endpoints; `writer` may call all.",
)
AUTH_RESPONSES = {
    401: {"model": ApiResponse[None], "description": "Missing, invalid or expired token"},
    403: {"model": ApiResponse[None], "description": "Token lacks the required role"},
}


def create_token(subject: str, roles: list[str], expires_in: timedelta = timedelta(hours=1)) -> str:
    claims = {"sub": subject, "roles": roles, "exp": datetime.now(timezone.utc) + expires_in}
    return jwt.encode(claims, os.environ["JWT_SECRET"], algorithm=ALGORITHM)


def is_allowed(method: str, roles: list[str]) -> bool:
    # "writer" may call every method; "reader" only read-only ones.
    return "writer" in roles or (method in READ_METHODS and "reader" in roles)


async def authenticate(request: Request, call_next):
    if request.url.path in PUBLIC_PATHS:
        return await call_next(request)

    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        return error_response(request, 401, "Missing bearer token", headers={"WWW-Authenticate": "Bearer"})

    try:
        claims = jwt.decode(
            token, os.environ["JWT_SECRET"], algorithms=[ALGORITHM], options={"require": ["exp", "sub"]}
        )
    except jwt.InvalidTokenError:
        return error_response(request, 401, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"})

    if not is_allowed(request.method, claims.get("roles", [])):
        return error_response(request, 403, "Insufficient role")

    request.state.user = claims["sub"]
    return await call_next(request)
