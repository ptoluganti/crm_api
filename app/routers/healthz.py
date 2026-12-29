import logging

import psycopg
from fastapi import APIRouter, Response, status

from app.database import connect_db
from app.models.responses import ApiResponse, failure, success
from app.request_context import Context, RequestContext

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/healthz", tags=["Healthz"])

HealthResponse = ApiResponse[dict[str, str]]


def database_status(response: Response, context: RequestContext) -> ApiResponse:
    try:
        with connect_db(connect_timeout=3) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error:
        logger.warning("PostgreSQL health check failed", exc_info=True)
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return failure(
            context,
            "Database unavailable",
            data={"status": "unavailable", "database": "unavailable"},
        )
    return success(context, {"status": "ok", "database": "connected"})


@router.get(
    "/",
    summary="Healthz route",
    description="Returns application and PostgreSQL connectivity status",
    response_model=HealthResponse,
)
def healthz(response: Response, context: Context) -> ApiResponse:
    return database_status(response, context)


@router.get(
    "/ready",
    summary="Readiness route",
    description="Checks whether PostgreSQL is available to serve requests",
    response_model=HealthResponse,
)
def ready(response: Response, context: Context) -> ApiResponse:
    return database_status(response, context)
