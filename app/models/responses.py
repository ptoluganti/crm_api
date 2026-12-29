from typing import Any, Generic, TypeVar

from fastapi import Request
from pydantic import BaseModel, Field

T = TypeVar("T")


class ErrorDetail(BaseModel):
    message: str = Field(..., description="Human-readable error message")
    details: Any | None = Field(None, description="Additional error information, such as validation errors")


class ApiResponse(BaseModel, Generic[T]):
    correlation_id: str = Field(..., description="Correlation ID from the X-Correlation-ID header, or generated")
    invocation_id: str = Field(..., description="Unique ID generated for this request")
    endpoint: str = Field(..., description="Request path")
    method: str = Field(..., description="HTTP method")
    data: T | None = Field(None, description="Response payload; null on errors")
    error: ErrorDetail | None = Field(None, description="Error information; null on success")


def api_response(request: Request, data: Any = None, error: ErrorDetail | None = None) -> ApiResponse:
    return ApiResponse(
        correlation_id=request.state.correlation_id,
        invocation_id=request.state.invocation_id,
        endpoint=request.url.path,
        method=request.method,
        data=data,
        error=error,
    )
