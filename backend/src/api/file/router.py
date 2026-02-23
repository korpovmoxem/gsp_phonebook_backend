import hashlib
import json
import base64

from fastapi import APIRouter, Request, BackgroundTasks, HTTPException, Response, Depends
from fastapi.responses import JSONResponse
import redis.asyncio as redis
from sqlalchemy.ext.asyncio import AsyncSession

from . import services
from src.api.auth.dependencies import (
    require_user_roles,
)
from src.dependencies import create_database_session
from . import schemas
from src.utils.exceptions import (
    FileGenerationNotFoundError,
    FileGenerationError,
)
from src.models.session import UserSession
from src.dependencies import (
    get_redis_cache_client
)

router = APIRouter(
    prefix="/file",
    tags=['file'],
)


async def file_key_handler(metadata, redis_cache_client: redis.Redis) -> tuple:
    normalized_json_params = json.dumps(metadata.model_dump(mode='json'), sort_keys=True, ensure_ascii=False)
    key = hashlib.sha256(normalized_json_params.encode('utf-8')).hexdigest()
    data = await redis_cache_client.get(key)
    return key, data


@router.get(
    "/download/{key}",
    summary="Скачать файл",
    description=(
            "Скачивает предварительно сгенерированный файл методами "
            "<code>/file/generate/*</code> по ключу <code>key</code>\n\n"
            "Требует cookie из <code>/auth/login</code>"
    ),
    response_description="Файл",
    status_code=200,
    responses={
        202: {"description": "Файл генерируется и еще не готов к скачиванию"},
        404: {"description": "Не найден файл по переданному ключу"},
        500: {"description": "При генерации файла произошла ошибка"}
    }
)
async def download_file_route(
        request: Request,
        key: str,
        redis_cache_client: redis.Redis = Depends(get_redis_cache_client),
        user_session: UserSession = Depends(require_user_roles(['phonebook_export']))
):
    result = await redis_cache_client.get(key)
    if result is None:
        raise FileGenerationNotFoundError
    elif result == schemas.GenerateFileStatus.ERROR.value:
        raise FileGenerationError
    elif result == schemas.GenerateFileStatus.PROCESSING.value:
        return JSONResponse(content={'status': schemas.GenerateFileStatus.PROCESSING.value}, status_code=202)

    result = json.loads(result)
    content_type = result.pop('content_type')
    if content_type == 'base64':
        result['content'] = base64.b64decode(result['content'])

    return Response(**result)


@router.post(
    "/generate/report/employee",
    summary="Создать файл с сотрудниками",
    description=(
            "Создает .xlsx файл со списком сотрудников \n\n"
            "Требует cookie из <code>/auth/login</code>\n\n"
            "Параметры: \n\n"
            "<code>filters</code> - Фильтры, по которым сотрудники будут выгружены в файл \n\n"
            "- <code>byEmployees</code> - Список <code>organizationId</code> ID организаций и "
            "<code>employees</code> ID сотрудников \n\n"
            "- <code>byDepartments</code> - Список <code>organizationId</code> ID организаций и "
            "<code>departments</code> ID департаментов \n\n"
            "<code>fields</code> - Список атрибутов сотрудников, которые попадут в файл"
    ),
    response_description="Ключ загрузки файла",
    status_code=200,
    responses={
        400: {"description": "Не был передан хотя бы один фильтр"}
    }
)
async def generate_employee_report_route(
        request: Request,
        generate_params: schemas.GenerateEmployeeReport,
        background_tasks: BackgroundTasks,
        redis_cache_client: redis.Redis = Depends(get_redis_cache_client),
        database_session: AsyncSession = Depends(create_database_session),
        user_session: UserSession = Depends(require_user_roles(['phonebook_export'])),
):
    if not generate_params.filters.byEmployees and not generate_params.filters.byDepartments:
        raise HTTPException(
            status_code=400,
            detail='Необходимо указать минимум один фильтр'
        )

    key, file = await file_key_handler(generate_params, redis_cache_client)
    if file is None:
        file_metadata = schemas.FileMetadata(
            title='Сотрудники',
            subject='Экспорт сотрудников телефонного справочника',
            description='Сформировано через phonebook.gsprom.ru',
            keywords='телефонный справочник, сотрудники',
            creator=user_session.access_info['email'],

        )
        await redis_cache_client.set(key, schemas.GenerateFileStatus.PROCESSING.value)
        background_tasks.add_task(
            func=services.create_employee_report,
            redis_cache_client=redis_cache_client,
            database_session=database_session,
            file_key=key,
            file_metadata=file_metadata,
            fields=generate_params.fields,
            employee_filters=generate_params.filters.byEmployees,
            department_filters=generate_params.filters.byDepartments,
        )

    return {'result': key}


@router.post(
    "/generate/calendar/meeting",
    summary="Создать встречу",
    description=(
            "Создает .ics файл с встречей с сотрудниками \n\n"
            "Требует cookie из <code>/auth/login</code>\n\n"
            "Параметры: \n\n"
            "<code>filters</code> - Фильтры, по которым сотрудники будут выгружены в файл \n\n"
            "- <code>byEmployees</code> - Список <code>organizationId</code> ID организаций и "
            "<code>employees</code> ID сотрудников \n\n"
            "- <code>byDepartments</code> - Список <code>organizationId</code> ID организаций и "
            "<code>departments</code> ID департаментов \n\n"
    ),
    response_description="Ключ загрузки файла",
    status_code=200,
    responses={
        400: {"description": "Не был передан хотя бы один фильтр"}
    }
)
async def generate_calendar_meeting_route(
        request: Request,
        generate_params: schemas.GenerateCalendarMeeting,
        background_tasks: BackgroundTasks,
        redis_cache_client: redis.Redis = Depends(get_redis_cache_client),
        database_session: AsyncSession = Depends(create_database_session),
        user_session: UserSession = Depends(require_user_roles(['phonebook_export'])),
):
    if not generate_params.filters.byEmployees and not generate_params.filters.byDepartments:
        raise HTTPException(
            status_code=400,
            detail='Необходимо указать минимум один фильтр'
        )

    key, file = await file_key_handler(generate_params, redis_cache_client)
    if file is None:
        await redis_cache_client.set(key, schemas.GenerateFileStatus.PROCESSING.value)
        background_tasks.add_task(
            func=services.create_calendar_meeting,
            redis_cache_client=redis_cache_client,
            database_session=database_session,
            file_key=key,
            employee_filters=generate_params.filters.byEmployees,
            department_filters=generate_params.filters.byDepartments,
        )

    return {'result': key}


async def get_users_with_permission_route(
        request: Request,
        user_session: UserSession = Depends(require_user_roles(['phonebook_export'])),
):
    pass




