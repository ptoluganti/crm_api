import logging

import psycopg
from fastapi import APIRouter, Request, Response, status

from app.database import connect_db
from app.models.responses import ApiResponse, ErrorDetail, api_response
from app.version import VERSION

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/healthz", tags=["Healthz"])


def database_status(request: Request, response: Response) -> ApiResponse:
    try:
        with connect_db(connect_timeout=3) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error:
        logger.warning("PostgreSQL health check failed", exc_info=True)
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return api_response(
            request,
            {"status": "unavailable", "database": "unavailable", "version": VERSION},
            ErrorDetail(message="Database unavailable"),
        )
    return api_response(request, {"status": "ok", "database": "connected", "version": VERSION})


@router.get(
    "/",
    summary="Healthz route",
    description="Returns application and PostgreSQL connectivity status",
    response_model=ApiResponse[dict[str, str]],
)
def healthz(request: Request, response: Response) -> ApiResponse:
    return database_status(request, response)


@router.get(
    "/ready",
    summary="Readiness route",
    description="Checks whether PostgreSQL is available to serve requests",
    response_model=ApiResponse[dict[str, str]],
)
def ready(request: Request, response: Response) -> ApiResponse:
    return database_status(request, response)
