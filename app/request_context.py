import re
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, Request
from pydantic import BaseModel, ConfigDict
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

CORRELATION_ID_HEADER = "X-Correlation-ID"
INVOCATION_ID_HEADER = "X-Invocation-ID"

# Client-supplied correlation IDs are echoed in headers and response bodies, so
# only accept short, header-safe values and replace anything else.
VALID_CORRELATION_ID = re.compile(r"[A-Za-z0-9._:-]{1,128}")


class RequestContext(BaseModel):
    model_config = ConfigDict(frozen=True)

    correlation_id: str
    invocation_id: str
    endpoint: str
    method: str


def new_request_context(scope: Scope) -> RequestContext:
    correlation_id = Headers(scope=scope).get(CORRELATION_ID_HEADER)
    if correlation_id is None or not VALID_CORRELATION_ID.fullmatch(correlation_id):
        correlation_id = str(uuid4())
    return RequestContext(
        correlation_id=correlation_id,
        invocation_id=str(uuid4()),
        endpoint=scope["path"],
        method=scope["method"],
    )


class RequestContextMiddleware:
    """Attaches a RequestContext to each HTTP request and echoes its IDs as headers.

    The context is stored in the shared scope state so that exception handlers
    running outside this middleware (unhandled 500 errors) can still read it.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        context = new_request_context(scope)
        scope.setdefault("state", {})["request_context"] = context

        async def send_with_ids(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers[CORRELATION_ID_HEADER] = context.correlation_id
                headers[INVOCATION_ID_HEADER] = context.invocation_id
            await send(message)

        await self.app(scope, receive, send_with_ids)


def get_request_context(request: Request) -> RequestContext:
    context = getattr(request.state, "request_context", None)
    if context is None:
        context = new_request_context(request.scope)
        request.state.request_context = context
    return context


Context = Annotated[RequestContext, Depends(get_request_context)]
