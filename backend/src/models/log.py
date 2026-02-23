from typing import Optional
from datetime import datetime

from pydantic import BaseModel, Field


def get_timestamp_now():
    return datetime.now().timestamp()


class OpenSearchLog(BaseModel):
    http_method: str
    response_code: Optional[int] = Field(default=None)
    create_datetime: float = Field(default_factory=get_timestamp_now)
    base_url: str
    endpoint: str
    query_params: dict
    body_params: dict
    session_user: Optional[str] = Field(default=None)
    ip_address: Optional[str] = Field(default=None)
