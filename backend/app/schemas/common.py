from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class ResponseMeta(BaseModel):
    page: int = 1
    page_size: int = 20
    total: int = 0


class PaginatedResponse(BaseModel, Generic[T]):
    data: list[T]
    meta: ResponseMeta


class MessageResponse(BaseModel):
    message: str


class BaseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
