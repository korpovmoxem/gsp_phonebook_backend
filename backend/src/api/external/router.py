from fastapi import APIRouter, Request, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from . import schemas
from src.utils.decorators import (
    router_result_formatter,
    router_result_caching
)
from src.api.external.services import get_external_phonebook
from src.dependencies import create_database_session



router = APIRouter(
    prefix="/external",
    tags=['external']
)


@router.get(
    "/phonebook",
    summary="Получить внешние справочники",
    description="Получить ссылки на справочники внешних организаций",
    response_description="Список ссылок",
    response_model=schemas.ResultGetExternalPhonebookResponse,
    status_code=200,

)
@router_result_caching(schemas.ResultGetExternalPhonebookResponse)
@router_result_formatter
async def get_external_phonebook_route(
        request: Request,
        database_session: AsyncSession = Depends(create_database_session)
):
    return await get_external_phonebook(database_session)