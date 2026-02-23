from typing import List
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class GetChangelogListResponse(BaseModel):
    version: str
    last_modified: str | datetime = Field(alias='lastModified')

    @field_validator('version')
    def delete_version_html_tag(cls, value):
        return value.replace('.md', '')

    @field_validator('last_modified')
    def normalize_last_modified_date(cls, value):
        if isinstance(value, datetime):
            return value.strftime('%Y-%m-%d')

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class ResultGetChangelogListResponse(BaseModel):
    result: List[GetChangelogListResponse]


class ResultGetChangelogResponse(BaseModel):
    result: str