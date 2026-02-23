from fastapi import APIRouter, Request, Response

from src.utils.decorators import (
    router_result_formatter,
)
from src.services.minio_service import (
    get_changelog_list,
    get_changelog,
    get_misc_image,
)
from . import schemas


router = APIRouter(
    prefix="/changelog",
    tags=['changelog']
)


@router.get(
    '',
    summary="Получить описание обновления",
    description=(
        "Получить описание обновления по его номеру версии <code>version</code>"
    ),
    response_description="HTML-текст",
    response_model=schemas.ResultGetChangelogResponse,
    status_code=200,
)
@router_result_formatter
async def get_changelog_info_router(
        request: Request,
        version: str,
):

    changelog = await get_changelog(version + '.md')
    return changelog.read().decode('utf-8')


@router.get(
    "/list",
    summary="Получить список всех версий обновлений",
    description=(
        "Получить список всех версий обновлений, для использования в <code>/changelog</code>"
    ),
    response_description="Список объектов версий обновлений",
    response_model=schemas.ResultGetChangelogListResponse,
    status_code=200,
)
@router_result_formatter
async def get_changelog_list_router(request: Request):
    changelog_list = await get_changelog_list()
    changelog_list_models = [
        schemas.GetChangelogListResponse(
            version = i._object_name,
            last_modified = i._last_modified,
        ) for i in changelog_list
    ]
    changelog_list_models = sorted(changelog_list_models, key=lambda model: model.version, reverse=True)
    return changelog_list_models


@router.get(
    "/image/{filename}",
    summary="Получить изображение обновления",
    description=(
        "Получение изображения по его названию <code>filename</code>, используемого в описании обновления"
    ),
    response_description=".jpeg изображение",
    responses={200: {'content': {'image/jpeg': {}}}},
    status_code=200,
)
async def get_image_route(
        request: Request,
        filename: str,
):
    filedata = await get_misc_image(filename)
    return Response(content=filedata.data, media_type="image/jpeg")
