from typing import Any

from pydantic import BaseModel, Field


class SuccessResponse(BaseModel):
    data: Any
    meta: dict[str, Any] = Field(default_factory=dict)


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total_items: int
    total_pages: int


class ErrorDetail(BaseModel):
    field: str | None = None
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    error: ErrorBody
