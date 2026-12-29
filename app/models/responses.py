from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

from app.request_context import RequestContext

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


def success(context: RequestContext, data: Any = None) -> ApiResponse:
    return ApiResponse(**context.model_dump(), data=data)


def failure(context: RequestContext, message: str, details: Any = None, data: Any = None) -> ApiResponse:
    return ApiResponse(
        **context.model_dump(), data=data, error=ErrorDetail(message=message, details=details)
    )
