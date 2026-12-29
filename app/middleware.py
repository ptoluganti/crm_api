import re
from uuid import uuid4

from fastapi import Request

CORRELATION_ID_HEADER = "X-Correlation-ID"
INVOCATION_ID_HEADER = "X-Invocation-ID"

# Only accept short, header-safe correlation IDs from clients.
VALID_CORRELATION_ID = re.compile(r"[A-Za-z0-9._:-]{1,128}")


def set_request_ids(request: Request) -> None:
    correlation_id = request.headers.get(CORRELATION_ID_HEADER, "")
    if not VALID_CORRELATION_ID.fullmatch(correlation_id):
        correlation_id = str(uuid4())
    request.state.correlation_id = correlation_id
    request.state.invocation_id = str(uuid4())


def request_id_headers(request: Request) -> dict[str, str]:
    return {
        CORRELATION_ID_HEADER: request.state.correlation_id,
        INVOCATION_ID_HEADER: request.state.invocation_id,
    }


async def add_request_ids(request: Request, call_next):
    set_request_ids(request)
    response = await call_next(request)
    response.headers.update(request_id_headers(request))
    return response
