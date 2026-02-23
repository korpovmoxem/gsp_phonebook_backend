from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.utils.funcs import (
    replace_quotes,
    str_value_to_int,
)

class GetOrganizationRequest(BaseModel):
    ID: int = Field(alias='id')

    model_config = ConfigDict(populate_by_name=True)


class GetOrganizationResponse(BaseModel):
    ID: int = Field(alias='id')
    Name: str = Field(alias='name')
    FullName: str = Field(alias='fullName')
    Order: int = Field(alias='order')

    @field_validator('Name', 'FullName')
    def change_name_quotes(cls, value):
        return replace_quotes(value)

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class GetOrganizationTreeChildrenResponse(BaseModel):
    ID: str | None = Field(alias='id', default=None)
    Name: str = Field(alias='name')
    Filial: int = Field(alias='filial', default=0)
    OrganizationID: int | str | None = Field(alias='organizationId', default=None)
    TreeID: Optional[int | str] = Field(alias='treeId', default=None)

    children: List['GetOrganizationTreeChildrenResponse'] = []

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    @field_validator('OrganizationID')
    def convert_organization_to_str(cls, value) -> str:
        return str_value_to_int(value)

    @field_validator('TreeID')
    def convert_tree_id_to_str(cls, value) -> str:
        return str_value_to_int(value)


class GetOrganizationTreeRootResponse(BaseModel):
    ID: int | str = Field(alias='id')
    Name: str = Field(alias='name')
    Root: bool = Field(alias='root', default=True)
    TreeID: Optional[int | str] = Field(alias='treeId', default=None)

    children: List[GetOrganizationTreeChildrenResponse] = []

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    @field_validator('Name')
    def change_name_quotes(cls, value):
        return replace_quotes(value)

    @field_validator('ID')
    def convert_organization_to_str(cls, value) -> str:
        return str_value_to_int(value)

    @field_validator('TreeID')
    def convert_tree_id_to_str(cls, value) -> str:
        return str_value_to_int(value)


class GetDepartmentResponse(BaseModel):
    ID: str = Field(alias='id')
    Name: str = Field(alias='name')
    ParentID: str = Field(alias='parentId')
    Order: int = Field(alias='order')
    Filial: int = Field(alias='filial')
    Level: int = Field(alias='level')
    OrganizationID: int | str = Field(alias='organizationId')

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    @field_validator('OrganizationID')
    def convert_organization_to_str(cls, value) -> str:
        return str_value_to_int(value)


class EditOrganizationOrder(BaseModel):
    organizations: list[int]


class EditDepartmentOrder(BaseModel):
    organizationId: int
    parentDepartmentId: str
    departments: list[str]


class ResultGetOrganizationResponse(BaseModel):
    result: List[GetOrganizationResponse]


class ResultGetDepartmentResponse(BaseModel):
    result: List[GetDepartmentResponse]


class ResultGetOrganizationTreeResponse(BaseModel):
    result: List[GetOrganizationTreeRootResponse]
