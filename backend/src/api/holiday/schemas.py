from pydantic import BaseModel, ConfigDict, Field


class GetHolidayResponse(BaseModel):
    ID: int = Field(alias='id')
    Name: str = Field(alias='name')
    StartMonth: int = Field(alias='startMonth')
    StartDay: int = Field(alias='startDay')
    EndMonth: int = Field(alias='endMonth')
    EndDay: int = Field(alias='endDay')

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class ResultGetHolidayResponse(BaseModel):
    result: GetHolidayResponse | None