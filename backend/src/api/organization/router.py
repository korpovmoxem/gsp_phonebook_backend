from fastapi import APIRouter, Request, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession
import redis.asyncio as redis

from . import schemas
from src.api.organization.services import (
    get_organization,
    get_organization_tree,
    edit_organization_order,
    edit_department_order,
)
from src.utils.decorators import (
    router_result_caching,
    router_result_formatter
)
from src.dependencies import (
    get_redis_cache_client,
    create_database_session,
)


router = APIRouter(
    prefix="/organization",
    tags=['organization']
)


@router.get(
    "",
    summary="Получить список организаций",
    response_description="Список организаций",
    response_model=schemas.ResultGetOrganizationResponse,
    status_code=200,
)
@router_result_caching(schemas.ResultGetOrganizationResponse)
@router_result_formatter
async def get_organization_route(
        request: Request,
        database_session: AsyncSession = Depends(create_database_session),
):
    return await get_organization(database_session)


@router.get(
    "/tree",
    summary="Получить древо структурных единиц",
    description="Получить структуру организаций и департаментов в древовидной структуре",
    response_description="Древо организаций",
    response_model=schemas.ResultGetOrganizationTreeResponse,
    status_code=200,
)
@router_result_caching(schemas.ResultGetOrganizationTreeResponse)
@router_result_formatter
async def get_organization_tree_route(
        request: Request,
        database_session: AsyncSession = Depends(create_database_session),
        redis_cache_client: redis.Redis = Depends(get_redis_cache_client),
):
    return await get_organization_tree(database_session, redis_cache_client)


@router.patch(
    "/edit/order",
    summary="Изменить порядок организаций",
    description=(
            "Изменяет порядок отображения организаций. Влияет на отображение во всех методах \n\n"
            "Параметры: \n\n"
            "<code>organizations</code> - список ID организаций отсортированный в необходимом порядке"
    ),
    response_description="Порядок изменен",
    status_code=204,
)
async def edit_organization_order_router(
        organizations: schemas.EditOrganizationOrder,
        database_session: AsyncSession = Depends(create_database_session),
        redis_cache_client: redis.Redis = Depends(get_redis_cache_client),
):
    await edit_organization_order(
        database_session=database_session,
        redis_cache_client=redis_cache_client,
        sorted_organizations=organizations.organizations,
    )
    return Response(status_code=204)


@router.patch(
    "/edit/department/order",
    summary="Изменить порядок подразделений",
    description=(
            "Изменяет порядок отображения подразделений. Влияет на отображение во всех методах \n\n"
            "Параметры: \n\n"
            "<code>organizationId</code> - ID организации \n\n"
            "<code>parentDepartmentId</code> - ID родительского подразделения \n\n"
            "<code>departments</code> - Отсортированный в необходимом порядке список ID подразделений, для которых "
            "подразделение с ID <code>parentDepartmentId</code> является родительским"
    ),
    response_description="Порядок изменен",
    status_code=204,
)
async def edit_department_order_router(
        departments: schemas.EditDepartmentOrder,
        database_session: AsyncSession = Depends(create_database_session),
        redis_cache_client: redis.Redis = Depends(get_redis_cache_client),

):
    await edit_department_order(
        session=database_session,
        redis_cache_client=redis_cache_client,
        organization_id=departments.organizationId,
        parent_department_id=departments.parentDepartment,
        sorted_departments=departments.departments,
    )
    return Response(status_code=204)