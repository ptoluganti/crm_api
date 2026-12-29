import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.middleware import request_id_headers
from app.models.responses import ErrorDetail, api_response

logger = logging.getLogger(__name__)


def error_response(request: Request, status_code: int, message: str, details=None, headers=None) -> JSONResponse:
    body = api_response(request, error=ErrorDetail(message=message, details=details))
    # Unhandled (500) errors skip the middleware, so add the ID headers here too.
    return JSONResponse(
        jsonable_encoder(body),
        status_code=status_code,
        headers={**(headers or {}), **request_id_headers(request)},
    )


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    if isinstance(exc.detail, str):
        return error_response(request, exc.status_code, exc.detail, headers=exc.headers)
    return error_response(request, exc.status_code, HTTPStatus(exc.status_code).phrase, exc.detail, exc.headers)


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return error_response(request, 422, "Request validation failed", jsonable_encoder(exc.errors()))


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error processing %s %s", request.method, request.url.path)
    return error_response(request, 500, "Internal server error")


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
