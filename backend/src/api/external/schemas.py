from typing import List, Optional, Dict, Any
from enum import Enum
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class GetExternalPhonebookResponse(BaseModel):
    URL: str = Field(alias='url')
    Name: str = Field(alias='name')

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class ResultGetExternalPhonebookResponse(BaseModel):
    result: List[GetExternalPhonebookResponse]