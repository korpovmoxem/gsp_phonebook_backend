from pydantic import BaseModel, ConfigDict, Field


class GetAuthUserInfoResponse(BaseModel):
    given_name: str = Field(alias='givenName')
    family_name: str = Field(alias='lastName')
    email: str = Field(alias='email')
    realm_access: dict = Field(alias='access')

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class ResultGetAuthorizationUrlResponse(BaseModel):
    result: str


class ResultGetAuthUserInfo(BaseModel):
    result: GetAuthUserInfoResponse


class ResultGetUserPhoto(BaseModel):
    result: str