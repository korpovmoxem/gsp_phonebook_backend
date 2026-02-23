from datetime import datetime
import secrets

from pydantic import BaseModel, Field


def get_current_timestamp() -> int:
    return int(datetime.now().timestamp())


class UserSession(BaseModel):
    access_info: dict
    refresh_token: str
    expires_in: int
    refresh_expires_in: int
    ip_address: str | None = Field(default=None)
    session_id: str = Field(default=secrets.token_urlsafe(32))
    created_at: int = Field(default_factory=get_current_timestamp)
    updated_at: int = Field(default_factory=get_current_timestamp)