from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import redis.asyncio as redis
import json

from src.database import Employee, EditedEmployee, Department
from src.utils.sql import sample_employee_row_query
from src.services.minio_service import get_photo
from src.utils import exceptions as app_exceptions
from src.utils.funcs import normalize_cache_key


async def get_user_photo(
        database_session: AsyncSession,
        email: str,
):
    async with database_session.begin():
        email = email.lower().strip()
        query = (
            sample_employee_row_query()
            .where(
                Employee.Email == email,
            )
        )
        employee_row = await database_session.execute(query)
        employee = employee_row.scalar()
        employee_email = employee.Email
        if not employee_email:
            return None
        photo = await get_photo(employee.OrganizationID, email, 512, 'binary')
        return photo


async def get_user_by_email(
    database_session: AsyncSession,
    email: str,
) -> Employee:
    async with database_session.begin():
        query = (
            sample_employee_row_query()
            .where(
                Employee.Email == email,
            )
        )
        employee_row = await database_session.execute(query)
        employee = employee_row.scalar()

        return employee


async def edit_user(
        database_session: AsyncSession,
        redis_cache_client: redis.Redis,
        email: str,
        edited_data: dict,
):
    async with database_session.begin():
        query = (
            sample_employee_row_query()
            .where(
                Employee.Email == email,
            )
        )
        employee_row = await database_session.execute(query)
        employee = employee_row.scalar()
        if not employee:
            raise app_exceptions.EmployeeNotFoundError

        # Запрет на редактирование высших менеджеров и ведущих менеджеров
        if employee.CategoryID in ['К002', 'К001']:
            raise app_exceptions.EmployeeNotEditableError

        query = select(EditedEmployee).where(EditedEmployee.ID == employee.ID)
        edited_employee_row = await database_session.execute(query)
        edited_employee = edited_employee_row.scalar()

        if edited_employee:
            for key, value in edited_data.items():
                setattr(edited_employee, key, value)
        else:
            edited_employee = EditedEmployee(ID=Employee.ID, **edited_data)
            database_session.add(edited_employee)
        await database_session.commit()

        # Очистка кэша модального окна
        await redis_cache_client.delete(normalize_cache_key(f'/employee/detail?id={Employee.ID}&organizationId={Employee.OrganizationID}'))


async def get_user_department_breadcrumbs(
        database_session: AsyncSession,
        redis_cache_client: redis.Redis,
        employee: Employee,
) -> list:
    tree_id_collection = await redis_cache_client.get('tree_id_collection')
    tree_id_collection = json.loads(tree_id_collection)
    async with database_session.begin():
        query = (
            select(Department)
            .where(employee.OrganizationID == Department.OrganizationID)
        )
        department_rows = await database_session.execute(query)
        departments = department_rows.scalars().all()
        current_department = employee.department
        breadcrumbs = list()
        while current_department.ParentID != '00000000-0000-0000-0000-000000000000':
            key = f'{current_department.OrganizationID}:{current_department.ID}'
            tree_id = tree_id_collection[key]
            current_department_dict = current_department.__dict__
            current_department_dict['TreeID'] = tree_id
            breadcrumbs.append(current_department_dict)
            current_department = next(filter(lambda parent: parent.ID == current_department.ParentID, departments))

        breadcrumbs.reverse()
        return breadcrumbs

