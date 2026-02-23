from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession
import redis.asyncio as redis

from src.dependencies import create_database_session
from src.utils.decorators import (
    router_result_formatter,
    router_result_caching,
)
from src.utils import exceptions as app_exceptions
from src.api.auth.dependencies import get_user_session_from_request
from src.models.session import UserSession
from . import services
from . import schemas
from src.api.employee.services import get_employee_detail
from src.dependencies import get_redis_cache_client


router = APIRouter(
    prefix='/user',
    tags=['user']
)


@router.get(
    "",
    summary="Получить информацию о текущем пользователе\n\n",
    description="Получает подробную информацию о пользователе для отображения на личной странице\n\n"
                "Требует cookie из <code>/auth/login</code>",
    response_model=schemas.ResultGetUserInfoResponse,
    status_code=200,
)
@router_result_formatter
async def get_user_info_router(
        request: Request,
        database_session: AsyncSession = Depends(create_database_session),
        redis_cache_client: redis.Redis = Depends(get_redis_cache_client),
        user_session: UserSession = Depends(get_user_session_from_request),
):
    user_email = user_session.access_info['email']
    employee = await services.get_user_by_email(
        database_session=database_session,
        email=user_email,
    )
    if not employee:
        raise app_exceptions.EmployeeNotFoundError

    employee_info = await get_employee_detail(
        database_session=database_session,
        employee_id=employee.ID,
        organization_id=employee.OrganizationID,
    )

    department_breadcrumbs = await services.get_user_department_breadcrumbs(
        database_session=database_session,
        redis_cache_client=redis_cache_client,
        employee=employee,
    )

    department_breadcrumbs_models = [
        schemas.GetDepartmentBreadcrumbResponse.model_validate(department) for department in department_breadcrumbs
    ]

    result = schemas.GetUserInfoResponse.model_validate(employee_info, from_attributes=True)
    result.department_breadcrumbs = department_breadcrumbs_models

    return result



@router.get(
    "/photo",
    summary="Получить фото текущего пользователя\n\n",
    description="Получает фото текущего пользователя\n\n"
                "Требует cookie из <code>/auth/login</code>",
    response_model=schemas.ResultGetUserPhotoResponse,
    status_code=200,
)
@router_result_formatter
async def get_user_photo_route(
        request: Request,
        database_session: AsyncSession = Depends(create_database_session),
        user_session: UserSession = Depends(get_user_session_from_request),
):
    user_email = user_session.access_info['email']
    return await services.get_user_photo(database_session, user_email)


@router.patch(
    "/edit",
    summary="Изменить данные сотрудника",
    description=(
            "Изменяет значения разрешенных атрибутов сотрудника \n\n"
            "Требует cookie из <code>/auth/login</code>\n\n"
            "Параметры: \n\n"
            "<code>mobileNumberPersonal</code> - Мобильный номер (личный) \n\n"
            "<code>workPlace</code> - Рабочее место \n\n"
            "<code>address</code> - Адрес \n\n"
    ),
    response_description='Данные изменены',
    status_code=204,
    responses={
        400: {"description": "Не переданы атрибуты для изменения"},
        401: {"description": "Пользователь не авторизован"},
        404: {"description": "Не найден сотрудник"},
        422: {"description": (
                "Некорректные данные: \n\n"
                "- Категория сотрудника недоступна для редактирования \n"
                "- Сотрудник без Email недоступен для редактирования \n"
        )},
    },
)
async def edit_employee_route(
        request: Request,
        edited_data: schemas.EditUserRequest,
        database_session: AsyncSession = Depends(create_database_session),
        redis_cache_client: redis.Redis = Depends(get_redis_cache_client),
        user_session: UserSession = Depends(get_user_session_from_request),
):
    # Исключаем не переданные атрибуты
    edited_data_dict = edited_data.model_dump(exclude_unset=True)

    # Проверяем были ли переданы атрибуты кроме обязательных двух
    if len(edited_data_dict) < 1:
        raise app_exceptions.NoParamsToEditEmployee

    user_email = user_session.access_info['email']

    await services.edit_user(
        database_session=database_session,
        redis_cache_client=redis_cache_client,
        email=user_email,
        edited_data=edited_data_dict
    )
    return Response(status_code=204)
