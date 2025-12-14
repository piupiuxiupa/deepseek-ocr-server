from typing import Optional, TypeVar, Generic
from pydantic import BaseModel, Field


class LimitCountIn(BaseModel):
    page_num: Optional[int] = Field(examples=[1], default=1, description="")
    page_size: Optional[int] = Field(examples=[10], default=10, description="")


class LimitCountOut(LimitCountIn):
    count: Optional[int] = Field(default=0)


T = TypeVar("T")


class APIResponse(LimitCountOut, Generic[T]):
    code: int = 200
    msg: str = "success"
    data: Optional[T] = None
