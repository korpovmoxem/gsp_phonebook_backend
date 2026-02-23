from fastapi import APIRouter, Request, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.holiday.services import get_holiday

from src.utils.decorators import (
    router_result_caching,
    router_result_formatter
)
from . import schemas
from src.dependencies import create_database_session


router = APIRouter(
    prefix='/holiday',
    tags=['holiday'],
)


@router.get(
    "",
    summary="Получить текущий праздник",
    description="Получить информацию о празднике, выпадающим на текущий день",
    response_model=schemas.ResultGetHolidayResponse,
    status_code=200,
)
@router_result_caching(schemas.ResultGetHolidayResponse)
@router_result_formatter
async def get_holiday_router(
        request: Request,
        database_session: AsyncSession = Depends(create_database_session),
):
    return await get_holiday(database_session)