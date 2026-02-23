from typing import Optional, List, Any
from datetime import date

from pydantic import BaseModel, Field, ConfigDict, field_validator

from src.api.employee.schemas import (
    GetEmployeeShortInfoResponse,
)
from src.utils.funcs import (
    replace_quotes,
    str_value_to_int,
    empty_value_to_none,
)


class GetDepartmentBreadcrumbResponse(BaseModel):
    ID: str = Field(alias='id')
    OrganizationID: int | str = Field(alias='organizationId')
    Name: str = Field(alias='name')
    TreeID: str | int = Field(alias='treeId')

    @field_validator('OrganizationID')
    def convert_organization_to_str(cls, value) -> str:
        return str_value_to_int(value)

    @field_validator('Name')
    def change_name_quotes(cls, value):
        return replace_quotes(value)

    @field_validator('TreeID')
    def convert_tree_id_to_str(cls, value) -> str:
        return str_value_to_int(value)

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class GetUserInfoResponse(BaseModel):
    ID: str = Field(alias='id')
    FullNameRus: str = Field(alias='fullNameRus')
    DepartmentID: str = Field(alias='departmentId')
    OrganizationID: int | str = Field(alias='organizationId')
    DepartmentName: Optional[str] = Field(alias='departmentName')
    OrganizationName: Optional[str] = Field(alias='organizationName')
    PositionTitle: str = Field(alias='positionTitle')
    Email: Optional[str] = Field(alias='email')
    TelephoneNumberCorp: Optional[str] = Field(alias='telephoneNumberCorp')
    ExternalNumber: Optional[str] = Field(alias='externalNumberCorp', default=None)
    MobileNumberCorp: Optional[str] = Field(alias='mobileNumberCorp', default=None)
    MobilePhonePrivate: Optional[str] = Field(alias='mobileNumberPersonal', default=None)
    WorkPlace: Optional[int | None | str] = Field(alias='workPlace', default=None)
    Address: Optional[str] = Field(alias='address', default=None)
    Birthday: Optional[date | str] = Field(alias='birthday', default=None)

    # | Any затычка для возможности генерации файлов с ленивой загрузкой
    assistants: Optional[List[GetEmployeeShortInfoResponse] | Any] = Field(default=None)
    managers: Optional[List[GetEmployeeShortInfoResponse] | Any] = Field(default=None)
    substitute_employees: Optional[List[GetEmployeeShortInfoResponse] | Any] = Field(alias='substituteEmployees', default=None)
    department_breadcrumbs: List[GetDepartmentBreadcrumbResponse] = Field(alias='departmentBreadcrumbs', default_factory=list)

    is_edit_available: bool = Field(alias='isEditAvailable', default=True)

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    @field_validator('OrganizationName')
    def change_name_quotes(cls, value):
        return replace_quotes(value)

    @field_validator('OrganizationID')
    def convert_organization_to_str(cls, value) -> str:
        return str_value_to_int(value)

    @field_validator('TelephoneNumberCorp')
    def phone_to_none(cls, value):
        return empty_value_to_none(value)

    @field_validator('WorkPlace')
    def empty_workplace_to_none(cls, value) -> int | None:
        if isinstance(value, str) and not value:
            value = None
        return value

    @field_validator('Birthday')
    def bool_with_children(cls, value):
        if value is None:
            return value
        return date.fromisoformat(value).strftime('%d.%m.%Y')


class EditUserRequest(BaseModel):
    MobilePhonePrivate: Optional[str] = Field(alias='mobileNumberPersonal', default=None)
    WorkPlace: Optional[int | None] = Field(alias='workPlace', default=None)
    Address: Optional[str] = Field(alias='address', default=None)

    model_config = ConfigDict(populate_by_name=True)


class ResultGetUserInfoResponse(BaseModel):
    result: GetUserInfoResponse


class ResultGetUserPhotoResponse(BaseModel):
    result: str