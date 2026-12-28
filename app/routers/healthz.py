import logging

import psycopg
from fastapi import APIRouter, Response, status

from app.database import connect_db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/healthz", tags=["Healthz"])


def database_status(response: Response) -> dict[str, str]:
    try:
        with connect_db(connect_timeout=3) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error:
        logger.warning("PostgreSQL health check failed", exc_info=True)
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unavailable", "database": "unavailable"}
    return {"status": "ok", "database": "connected"}


@router.get(
    "/",
    summary="Healthz route",
    description="Returns application and PostgreSQL connectivity status",
)
def healthz(response: Response) -> dict[str, str]:
    return database_status(response)


@router.get(
    "/ready",
    summary="Readiness route",
    description="Checks whether PostgreSQL is available to serve requests",
)
def ready(response: Response) -> dict[str, str]:
    return database_status(response)
