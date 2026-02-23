from typing import Optional
from enum import Enum
from datetime import datetime, timezone

from pydantic import BaseModel, Field, field_validator

from src.api.employee import schemas as employee_schemas


class FileResponseMetadata(Enum):
    XLSX = {
        'headers': {
            'Content-Disposition': 'attachment; filename="phonebook_employees.xlsx"'
        },
        'media_type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'content_type': 'base64',
    }
    ICS = {
        'headers': {
            "Content-Disposition": 'attachment; filename="meeting.ics"'
        },
        'media_type': 'text/calendar',
        'content_type': 'str',
    }


class FileMetadata(BaseModel):
    title: str
    subject: str
    creator: str
    description: str
    keywords: str
    created: datetime = Field(default=datetime.now(tz=timezone.utc))
    modified: datetime = Field(default=datetime.now(tz=timezone.utc))


class GenerateFileStatus(Enum):
    PROCESSING = 'processing'
    ERROR = 'error'


class FileEmployeeFilter(BaseModel):
    organizationId: int
    employees: list[str]


class FileDepartmentEmployeeFilters(BaseModel):
    organizationId: int
    departments: list[str]


class FileFilters(BaseModel):
    byEmployees: Optional[list[FileEmployeeFilter] | None] = Field(default=None)
    byDepartments: Optional[list[FileDepartmentEmployeeFilters] | None] = Field(default=None)


class GenerateEmployeeReport(BaseModel):
    filters: FileFilters
    fields: Optional[list[str] | None] = Field(default=None)

    @field_validator('fields')
    @classmethod
    def validate_field_key(cls, v: Optional[list[str] | None]):
        if v is None:
            return v
        for key in v:
            if key not in employee_schemas.EmployeeField.__members__.keys():
                raise ValueError(f'Недопустимый атрибут: {key}. Допустимые значения: {list(employee_schemas.EmployeeField.__members__.keys())}')
        return v


class GenerateCalendarMeeting(BaseModel):
    filters: FileFilters
