from typing import List, Optional, Dict, Any
from enum import Enum
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from src.utils.funcs import (
    empty_value_to_none,
    replace_quotes,
    str_value_to_int,
)


class EmployeeField(Enum):
    fullNameRus = 'ФИО'
    departmentName = 'Подразделение'
    organizationName = 'Организация'
    positionTitle = 'Должность'
    email = 'Электронная почта'
    telephoneNumberCorp = 'Внутренний номер'
    externalNumberCorp = 'Городской номер'
    mobileNumberCorp = 'Мобильный (рабочий)'
    mobileNumberPersonal = 'Мобильный (дополнительный)'
    #workPlace = 'Рабочее место'
    address = 'Адрес'
    status = 'Статус'



class GetEmployeeTableRequest(BaseModel):
    DepartmentID: str = Field(alias='departmentId', default=None)
    OrganizationID: int | str = Field(alias='organizationId')
    limit: Optional[int] = Field(default=None)
    with_children: bool | None = Field(alias='withChildren', default=True)

    model_config = ConfigDict(populate_by_name=True)

    '''
    @model_validator(mode='after')
    def set_limit_to_organization(self):
        if self.OrganizationID is not None and self.DepartmentID is None:
            object.__setattr__(self, 'limit', 100)
        return self
    '''

    @model_validator(mode='after')
    def organization_without_children(self):
        if self.OrganizationID is not None and self.DepartmentID is None:
            object.__setattr__(self, 'with_children', False)
        return self

    @field_validator('with_children')
    def bool_with_children(cls, value):
        if value is None:
            return True
        return value


class EmployeeStatus(BaseModel):
    description: Optional[str]
    img: Optional[str]

    ConfigDict(populate_by_name=True)

class EmployeeAchievement(BaseModel):
    description: Optional[str]
    img: Optional[str]

    ConfigDict(populate_by_name=True)


class GetEmployeeTableResponse(BaseModel):
    ID: str = Field(alias='id')
    FullNameRus: str = Field(alias='fullNameRus')
    PositionTitle: str = Field(alias='positionTitle')
    Email: Optional[str] = Field(alias='email')
    TelephoneNumberCorp: Optional[str] = Field(alias='telephoneNumberCorp')
    Birthday: Optional[date | str] = Field(alias='birthday', default=None, exclude=True)
    AliasPositionTitle: Optional[str | None] = Field(default=None, alias='aliasPositionTitle')

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    @field_validator('TelephoneNumberCorp')
    def phone_to_none(cls, value):
        return empty_value_to_none(value)

    @field_validator('Birthday')
    def birthday_to_str(cls, value) -> str | None:
        if value is not None and isinstance(value, date):
            return value.isoformat()
        return value
    '''
    @model_validator(mode='after')
    def is_birthday(self):
        if self.Birthday is not None and date.today().strftime('-%m-%d') in self.Birthday:
            self.IsBirthday = True
        return self
    '''


class GetTreeEmployeeTableResponse(BaseModel):
    DepartmentID: str = Field(alias='departmentId')
    DepartmentName: str = Field(alias='departmentName')
    OrganizationID: int | str = Field(alias='organizationId')
    OrganizationName: str = Field(alias='organizationName')
    employees: List[GetEmployeeTableResponse]
    children: List['GetTreeEmployeeTableResponse']

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    @field_validator('OrganizationName')
    def change_name_quotes(cls, value):
        return replace_quotes(value)

    @field_validator('OrganizationID')
    def convert_organization_to_str(cls, value) -> str:
        return str_value_to_int(value)


class GetEmployeeBirthdaysResponse(BaseModel):
    FullNameRus: str = Field(alias='fullNameRus')
    Email: Optional[str] = Field(alias='email', default=None)
    OrganizationName: str = Field(alias='organizationName')


    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    @field_validator('OrganizationName')
    def change_name_quotes(cls, value):
        return replace_quotes(value)


class GetEmployeeBirthdayDateGroupResponse(BaseModel):
    date: date | str
    employees: List[GetEmployeeBirthdaysResponse]

    @field_validator('date')
    def date_to_str(cls, value):
        if isinstance(value, date):
            value = value.isoformat()
        return value


class GetEmployeeDetailRequest(BaseModel):
    ID: str = Field(alias='id')
    OrganizationID: int | str = Field(alias='organizationId')

    model_config = ConfigDict(populate_by_name=True)


class GetEmployeeShortInfoResponse(BaseModel):
    ID: str = Field(alias='id')
    OrganizationID: int | str = Field(alias='organizationId')
    FullNameRus: str = Field(alias='fullName')

    model_config = ConfigDict(populate_by_name=True)

    @field_validator('OrganizationID')
    def convert_organization_to_str(cls, value) -> str:
        return str_value_to_int(value)


class GetEmployeeDetailResponse(BaseModel):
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
    Birthday: Optional[date | str] = Field(alias='birthday', default=None, exclude=True)
    IsBirthday : bool = Field(alias='isBirthday', default=False)

    # | Any затычка для возможности генерации файлов с ленивой загрузкой
    assistants: Optional[List[GetEmployeeShortInfoResponse] | Any] = Field(default=None)
    managers: Optional[List[GetEmployeeShortInfoResponse] | Any] = Field(default=None)
    substitute_employees: Optional[List[GetEmployeeShortInfoResponse] | Any] = Field(alias='substituteEmployees', default=None)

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
    def birthday_to_str(cls, value) -> str | None:
        if value is not None and isinstance(value, date):
            return value.isoformat()
        return value

    @model_validator(mode='after')
    def is_birthday(self):
        if self.Birthday is not None and date.today().strftime('-%m-%d') in self.Birthday:
            self.IsBirthday = True
        return self


class EmployeePhotoSize(Enum):
     full = '512'
     mini = '96'


class GetEmployeeImageRequest(BaseModel):
    ID: str = Field(alias='id')
    OrganizationID: str | int = Field(alias='organizationId')
    PhotoSize: EmployeePhotoSize = Field(alias='photoSize')

    model_config = ConfigDict(populate_by_name=True)


class GetEmployeeImageResponse(BaseModel):
    statuses: List[Optional[EmployeeStatus]]
    achievements: List[Optional[EmployeeAchievement]]
    photo: Optional[str]


class EditEmployeeRequest(BaseModel):
    ID: str = Field(alias='id')
    OrganizationID: int | str = Field(alias='organizationId')
    MobilePhonePrivate: Optional[str] = Field(alias='mobileNumberPersonal', default=None)
    ExternalNumber: Optional[str] = Field(alias='externalNumberCorp', default=None)
    WorkPlace: Optional[int | None] = Field(alias='workPlace', default=None)
    Address: Optional[str] = Field(alias='address', default=None)

    model_config = ConfigDict(populate_by_name=True)


class SearchType(Enum):
    FullName = 'fullName'
    Phone = 'phone'
    Email = 'email'
    Position = 'position'
    Department = 'department'


class SearchEmployeeRequest(BaseModel):
    value: str
    type: SearchType
    organizations: Optional[list[int] | None] = Field(default=None)
    limit: Optional[int] = Field(default=None)

    model_config = ConfigDict(populate_by_name=True)

    @field_validator('type')
    def search_type_to_str(cls, value) -> str:
        return value.value


class SearchEmployeeDepartment(BaseModel):
    DepartmentID: str = Field(alias='departmentId')
    OrganizationID: int | str = Field(alias='organizationId')
    DepartmentName: str = Field(alias='departmentName')

    employees: List[GetEmployeeTableResponse]

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    @field_validator('OrganizationID')
    def convert_organization_to_str(cls, value) -> str:
        return str_value_to_int(value)


class SearchEmployeeResponse(BaseModel):
    OrganizationID: int | str = Field(alias='organizationId')
    OrganizationName: str = Field(alias='organizationName')

    departments: List[SearchEmployeeDepartment]

    @field_validator('OrganizationName')
    def change_name_quotes(cls, value):
        return replace_quotes(value)

    @field_validator('OrganizationID')
    def convert_organization_to_str(cls, value) -> str:
        return str_value_to_int(value)

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class SendVerificationCodeRequest(BaseModel):
    ID: str = Field(alias='id')
    OrganizationID: int | str = Field(alias='organizationId')

    model_config = ConfigDict(populate_by_name=True)


class EditEmployeeOrder(BaseModel):
    organizationId: int
    departmentId: str
    employees: list[str]


class ResultGetEmployeeResponse(BaseModel):
    result: List[GetEmployeeTableResponse]


class ResultGetTreeEmployeeTableResponse(BaseModel):
    result: GetTreeEmployeeTableResponse


class ResultGetEmployeeDetailResponse(BaseModel):
    result : GetEmployeeDetailResponse | None


class ResultSearchEmployeeResponse(BaseModel):
    result: List[SearchEmployeeResponse]


class ResultSendVerificationCode(BaseModel):
    result: str


class ResultEmployeeBirthdaysDateGroupResponse(BaseModel):
    result: List[GetEmployeeBirthdayDateGroupResponse]


class ResultGetEmployeeImageResponse(BaseModel):
    result: GetEmployeeImageResponse


class ResultGetEmployeeFieldResponse(BaseModel):
    result: Dict[str, str]