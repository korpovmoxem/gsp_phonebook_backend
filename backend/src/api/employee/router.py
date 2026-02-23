from typing import Annotated

import redis
from fastapi import APIRouter, Request, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from src.utils.decorators import (
    router_result_caching,
    router_result_formatter
)
from . import services, schemas
from src.utils.exceptions import (
    NoParamsToEditEmployee,
)
from src.dependencies import (
    create_database_session,
    get_redis_verification_codes_client,
    get_redis_cache_client,
)


router = APIRouter(
    prefix="/employee",
    tags=['employee']
)


@router.get(
    "",
    summary="Получить список сотрудников",
    description=(
            "Получение списка сотрудников с минимальным количеством информации, "
            "необходимой для отображения в табличном виде. \n\n"
            "Параметры: \n\n"
            "<code>departmentId</code> - ID подразделения \n\n"
            "<code>organizationId</code> - ID организации \n\n"
            "<code>limit</code> - ограничение количества выгружаемых сотрудников \n\n"
            "<code>withChildren</code> - выгрузка сотрудников дочерних подразделений \n\n"
    ),
    response_description="Подразделение с сотрудниками и вложенными подразделениями",
    response_model=schemas.ResultGetTreeEmployeeTableResponse,
    status_code=200,
)
@router_result_caching(schemas.ResultGetTreeEmployeeTableResponse)
@router_result_formatter
async def get_employee_route(
        request: Request,
        employee_request: Annotated[schemas.GetEmployeeTableRequest, Query()],
        database_session: AsyncSession = Depends(create_database_session),
):
    return await services.get_employee(
        database_session=database_session,
        department_id=employee_request.DepartmentID,
        organization_id=employee_request.OrganizationID,
        with_children=employee_request.with_children,
        limit=employee_request.limit,
    )


@router.get(
    "/management",
    response_model=schemas.ResultGetTreeEmployeeTableResponse,
    description="Отказываюсь это комментировать"
)
@router_result_caching(schemas.ResultGetTreeEmployeeTableResponse)
@router_result_formatter
async def get_employee_management_route(
        request: Request,
        database_session: AsyncSession = Depends(create_database_session),
):
    return await services.get_employee_management(database_session)


@router.get(
    "/detail",
    summary="Получить информацию о сотруднике",
    description=(
            "Получение полной информации о сотруднике для отображения в карточке \n\n"
            "Параметры: \n\n"
            "<code>id</code> - ID сотрудника \n\n"
            "<code>organizationId</code> - ID организации \n\n"
    ),
    response_description="Объект с атрибутами сотрудника",
    response_model=schemas.ResultGetEmployeeDetailResponse,
    status_code=200,
)
@router_result_caching(schemas.ResultGetEmployeeDetailResponse)
@router_result_formatter
async def get_employee_detail_route(
        request: Request,
        employee_request: Annotated[schemas.GetEmployeeDetailRequest, Query()],
        database_session: AsyncSession = Depends(create_database_session),
):
    return await services.get_employee_detail(
        database_session=database_session,
        employee_id=employee_request.ID,
        organization_id=employee_request.OrganizationID
    )


@router.get(
    "/image",
    summary="Получить изображения сотрудника",
    description=(
        "Получение изображений (фото, статусы, достижения) сотрудника \n\n"
        "Параметры: \n\n"
        "<code>id</code> - ID сотрудника \n\n"
        "<code>organizationId</code> - ID организации \n\n"
        "<code>photoSize</code> - Размер фото сотрудника. Допустимые значения: "
        "<code>96</code>, <code>512</code>"
    ),
    response_description="Списки с изображениями",
    response_model=schemas.ResultGetEmployeeImageResponse,
    status_code=200,
)
@router_result_caching(schemas.ResultGetEmployeeImageResponse)
@router_result_formatter
async def get_employee_image_route(
        request: Request,
        employee_request: Annotated[schemas.GetEmployeeImageRequest, Query()],
        database_session: AsyncSession = Depends(create_database_session),
):
    return await services.get_employee_image(
        employee_id=employee_request.ID,
        organization_id=employee_request.OrganizationID,
        photo_size=int(employee_request.PhotoSize.value),
        database_session=database_session,
    )


@router.get(
    "/search",
    summary="Поиск сотрудников",
    description=(
            "Поиск сотрудников по одному из атрибутов \n\n"
            "Параметры: \n\n"
            "<code>value</code> - Поисковой запрос (искомое значение атрибута) \n\n"
            "<code>type</code> - Атрибут поиска. Допустимые значения: \n\n"
            "- <code>fullName</code> - ФИО \n\n"
            "- <code>phone</code> - Внутренний телефон \n\n"
            "- <code>email</code> - Электронная почта \n\n"
            "- <code>position</code> - Должность \n\n"
            "- <code>department</code> - Название подразделения \n\n"
            "<code>organizations</code> - ID организаций для ограничения поиска по компаниям\n\n"
            "<code>limit</code> - Ограничение количества выдаваемых сотрудников \n\n"
    ),
    response_description="Список сотрудников, аналогичный <code>/employee</code>",
    response_model=schemas.ResultSearchEmployeeResponse,
    status_code=200,
)
@router_result_caching(schemas.ResultSearchEmployeeResponse)
@router_result_formatter
async def employee_search_route(
        request: Request,
        search_attrs: Annotated[schemas.SearchEmployeeRequest, Query()],
        database_session: AsyncSession = Depends(create_database_session),
):
    return await services.employee_search(
        database_session=database_session,
        search_value=search_attrs.value,
        search_type=search_attrs.type,
        organizations=search_attrs.organizations,
        search_limit=search_attrs.limit,
    )


@router.post(
    "/verification",
    summary="Отправить код верификации",
    description=(
            "Отправляет код верификации на почту сотрудника \n\n"
            "Параметры: \n\n"
            "<code>id</code> - ID сотрудника \n\n"
            "<code>organizationId</code> - ID организации \n\n"
    ),
    response_description="Код отправлен",
    response_model=schemas.ResultSendVerificationCode,
    status_code=200,
    responses={
        200: {"description": "Код отправлен"},
        404: {"description": "Не найден сотрудник"},
        422: {"description": (
            "Некорректные данные: \n\n"
            "- Категория сотрудника недоступна для редактирования \n"
            "- Сотрудник без Email недоступен для редактирования \n"
        )},
        429: {"description": (
            "Ограничение отправки кода: \n\n"
            "- Превышен лимит попыток редактирования данных \n"
            "- Превышен лимит попыток отправки кода"
        )}
    },
    deprecated=True,
)
@router_result_formatter
async def send_verification_code_route(
        employee_request: schemas.SendVerificationCodeRequest,
        database_session: AsyncSession = Depends(create_database_session),
        redis_verification_codes_client: redis.Redis = Depends(get_redis_verification_codes_client),
):
    return await services.send_verification_code(
        database_session=database_session,
        redis_verification_codes_client=redis_verification_codes_client,
        employee_id=employee_request.ID,
        organization_id=employee_request.OrganizationID,
    )


@router.patch(
    "/edit",
    summary="Изменить данные сотрудника",
    description=(
            "Изменяет значения разрешенных атрибутов сотрудника \n\n"
            "Параметры: \n\n"
            "<code>verification_code</code> - Код верификации, отправленный <code>/employee/verification</code> \n\n"
            "<code>id</code> - ID сотрудника (иммутабельный атрибут) \n\n"
            "<code>organizationId</code> - ID организации (иммутабельный атрибут) \n\n"
            "<code>mobileNumberPersonal</code> - Мобильный номер (личный) \n\n"
            "<code>externalNumberCorp</code> - Городской номер \n\n"
            "<code>workPlace</code> - Рабочее место \n\n"
            "<code>address</code> - Адрес \n\n"
    ),
    response_description='Данные изменены',
    status_code=204,
    responses={
        400: {"description": "Не переданы атрибуты для изменения"},
        401: {"description": "Неверный код верификации"},
        404: {"description": "Не найден сотрудник"},
        422: {"description": (
                "Некорректные данные: \n\n"
                "- Категория сотрудника недоступна для редактирования \n"
                "- Сотрудник без Email недоступен для редактирования \n"
        )},
        429: {"description": (
                "Ограничение отправки кода: \n\n"
                "- Превышен лимит попыток редактирования данных \n"
        )}
    },
    deprecated=True,
)
async def edit_employee_route(
        request: Request,
        edited_data: schemas.EditEmployeeRequest,
        verification_code: str,
        database_session: AsyncSession = Depends(create_database_session),
        redis_verification_codes_client: redis.Redis = Depends(get_redis_verification_codes_client),
        redis_cache_client: redis.Redis = Depends(get_redis_cache_client),
):
    # Исключаем не переданные атрибуты
    edited_data_dict = edited_data.model_dump(exclude_unset=True)

    # Проверяем были ли переданы атрибуты кроме обязательных двух
    if len(edited_data_dict) <= 2:
        raise NoParamsToEditEmployee

    edited_data_dict.pop('ID')
    edited_data_dict.pop('OrganizationID')

    await services.edit_employee(
        database_session=database_session,
        redis_verification_codes_client=redis_verification_codes_client,
        redis_cache_client=redis_cache_client,
        verification_code=verification_code,
        employee_id=edited_data.ID,
        organization_id=edited_data.OrganizationID,
        edited_data=edited_data_dict
    )
    return Response(status_code=204)


@router.patch(
    "/edit/order",
    summary="Изменить порядок сотрудников",
    description=(
            "Изменить порядок отображения сотрудников в рамках своего подразделения \n\n"
            "Параметры: \n\n"
            "<code>organizationId</code> - ID организации \n\n"
            "<code>departmentId</code> - ID подразделения \n\n"
            "<code>employees</code> - Список ID сотрудников, отсортированные в нужном порядке"
    ),
    response_description="Порядок сотрудников изменен",
    status_code=204,

)
async def edit_employee_order_route(
        request: Request,
        sorted_employees: schemas.EditEmployeeOrder,
        database_session: AsyncSession = Depends(create_database_session),
        redis_cache_client: redis.Redis = Depends(get_redis_cache_client),
):
    await services.edit_employee_orders(
        database_session=database_session,
        redis_cache_client=redis_cache_client,
        organization_id=sorted_employees.organizationId,
        department_id=sorted_employees.departmentId,
        sorted_employees=sorted_employees.employees,
    )
    return Response(status_code=204)


@router.get(
    "/birthday",
    summary="Получить список дней рождений",
    description="Получение списка сотрудников, у которых день рождение в ближайшие 10 дней",
    response_description="Список сотрудников",
    response_model=schemas.ResultEmployeeBirthdaysDateGroupResponse,
    status_code=200,
)
@router_result_caching(schemas.ResultEmployeeBirthdaysDateGroupResponse)
@router_result_formatter
async def get_employee_birthday_route(
        request: Request,
        database_session: AsyncSession = Depends(create_database_session),
):
    return await services.get_employee_birthday(database_session)


@router.get(
    "/field",
    summary="Получить названия атрибутов сотрудника",
    description=(
        "Получить названия атрибутов и их названия на русском языке"
    ),
    response_description="Объект с полями",
    response_model=schemas.ResultGetEmployeeFieldResponse,
    status_code=200,
)
@router_result_formatter
async def get_employee_field_router(
        request: Request,
):
    return {field.name: field.value for field in schemas.EmployeeField}


@router.get('/count')
async def get_all_employees_count(
        request: Request,
        database_session: AsyncSession = Depends(create_database_session)
):
    return await services.get_all_employees_count(
        database_session=database_session
    )
