import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.models.responses import failure
from app.request_context import (
    CORRELATION_ID_HEADER,
    INVOCATION_ID_HEADER,
    get_request_context,
)

logger = logging.getLogger(__name__)


def error_response(
    request: Request,
    status_code: int,
    message: str,
    details=None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    context = get_request_context(request)
    body = failure(context, message, details)
    return JSONResponse(
        status_code=status_code,
        content=jsonable_encoder(body),
        # Unhandled errors are rendered outside RequestContextMiddleware, so set
        # the ID headers here as well.
        headers={
            **(headers or {}),
            CORRELATION_ID_HEADER: context.correlation_id,
            INVOCATION_ID_HEADER: context.invocation_id,
        },
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    if isinstance(exc.detail, str):
        message, details = exc.detail, None
    else:
        message, details = HTTPStatus(exc.status_code).phrase, exc.detail
    return error_response(request, exc.status_code, message, details, exc.headers)


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return error_response(request, 422, "Request validation failed", jsonable_encoder(exc.errors()))


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error processing %s %s", request.method, request.url.path)
    return error_response(request, 500, "Internal server error")


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
