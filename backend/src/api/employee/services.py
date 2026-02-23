import random
from datetime import datetime, timedelta, date
from types import SimpleNamespace
from typing import Optional, Iterable
import os
import asyncio

from sqlalchemy import func, select, and_, or_
from sqlalchemy.orm import joinedload
from sqlalchemy.ext.asyncio import AsyncSession
import redis.asyncio as redis

from src.database import (
    Organization,
    Department,
    Employee,
    Assistant,
    EditedEmployee,
    PrefixPhone,
    EmployeeSubstitute,
)
from . import schemas
from src.services.smtp_service import async_send_email
from src.utils.sql import (
    sample_employee_row_query,
    active_employee_filter,
    employee_order_by,
    departments_order_by,
    sample_employee_detail_query,
)
from src.utils import exceptions as app_exceptions
from src.services.minio_service import (
    get_achievement_img,
    get_status_img,
    get_photo,
)
from src.utils.localcache import get_local_cache, set_local_cache
from src.utils.funcs import (
    get_next_day_expire_date_unix,
    normalize_cache_key,
    change_objects_order,
)


def get_verification_mail_template():
    with open(f'{os.path.dirname(os.path.abspath(__file__))}{os.sep}verification_mail.html', 'r', encoding='utf-8') as file:
        return file.read()


def format_assistant_id(assistant: Assistant, current_employee_id: str) -> Optional[schemas.GetEmployeeShortInfoResponse]:
    """
    Форматирование ID помощника (ID) и ID менеджера (ManagerID)
    к единому полю ID
    """
    if assistant.ID == current_employee_id:
        return schemas.GetEmployeeShortInfoResponse(
            ID=assistant.ManagerID,
            FullNameRus=assistant.manager.FullNameRus,
            OrganizationID=assistant.manager.OrganizationID
        )
    elif assistant.ManagerID == current_employee_id:
        return schemas.GetEmployeeShortInfoResponse(
            ID=assistant.ID,
            FullNameRus=assistant.assistant.FullNameRus,
            OrganizationID=assistant.assistant.OrganizationID
        )


def normalize_search_value(value: str) -> str:
    """
    Форматирование заменяемых букв строки поиска
    и удаление лишних символов
    """
    return (
        value.lower()
        .replace('ё', 'е')
        .strip()
    )


async def get_status_images(employee: Employee) -> list[dict]:
    status_keys = list()
    if employee.Boleet or employee.Otpusk or employee.Decret:
        status_keys.append('notAvailable')
    elif employee.Komandirovka:
        status_keys.append('businessTrip')

    if employee.Birthday and datetime.now().strftime('%m-%d') == employee.Birthday.strftime('%m-%d'):
        status_keys.append('birthday')

    return [await get_cached_image(status, get_status_img) for status in status_keys]


async def get_achievement_images(employee: Employee) -> list[dict]:
    achievements = []
    if employee.achievements:
        if getattr(employee.achievements, 'BestWorker', False):
            achievements.append('bestWorker')

    return [await get_cached_image(ach, get_achievement_img) for ach in achievements]


async def get_photo_urls(employee: Employee, size: int) -> Optional[str]:
    """
    Если фото большого размера не найдено - загружает миниатюру
    :param size: 96 или 512
    """
    photo = None
    if employee.Email:
        org_id = employee.OrganizationID
        email = employee.Email
        if size == 512:
            photo = await get_photo(org_id, email, 512, 'binary')
            if not photo:
                photo = await get_photo(org_id, email, 96, 'binary')
        elif size == 96:
            photo = await get_photo(org_id, email, 96, 'binary')

    return photo


async def get_cached_image(
    key: str,
    fetch_func: callable,
    expire_func: callable = get_next_day_expire_date_unix,
    mode: str = 'binary',
) -> dict:
    """
    Получает данные из локального кэша или загружает их через fetch_func и сохраняет в кэш.
    """
    cached = await get_local_cache(key)
    if cached:
        return cached

    result = await fetch_func(key, mode)
    expire = expire_func()
    await set_local_cache(key, result, expire=expire)

    return result


async def build_employee_tree(
        department_id: str | None,
        with_children: bool,
        limit: int,
        organization_employees: Iterable[Employee],
        organization_departments: Iterable[Department],
) -> schemas.GetTreeEmployeeTableResponse:
    """
    Рекурсивное формирование дерева дочерних подразделений и сотрудниками в них
    """
    node_employees = list(organization_employees)
    if department_id:
        node_employees = list(filter(lambda employee: employee.DepartmentID == department_id, node_employees))

    employee_models = [schemas.GetEmployeeTableResponse.model_validate(employee, by_name=True) for employee in node_employees]


    '''
    Если в департаменте или в компании есть хотя бы один сотрудник,
    то берем атрибуты для построения дерева из него.
    Если департамент пустой, формируем запрос на получение департамента из БД
    '''
    department = next(filter(lambda dep: dep.ID == department_id, organization_departments))
    department_id = department.ID
    department_name = department.Name
    organization_id = department.organization.ID
    organization_name = department.organization.Name

    tree_model = schemas.GetTreeEmployeeTableResponse(
        DepartmentID=department_id,
        DepartmentName=department_name,
        OrganizationID=organization_id,
        OrganizationName=organization_name,
        employees=employee_models,
        children=[],
    )
    if with_children is False or department_id is None:
        return tree_model

    node_departments = list(filter(lambda department: department.ParentID == department_id, organization_departments))
    for child in node_departments:
        child_info = await build_employee_tree(
                department_id=child.ID,
                with_children=with_children,
                limit=limit,
                organization_employees=organization_employees,
                organization_departments=organization_departments,
            )
        tree_model.children.append(child_info)

    return tree_model


async def get_employee(
        database_session: AsyncSession,
        department_id: str,
        organization_id: str | int,
        with_children: bool,
        limit: int | None,
):
    async with database_session.begin():
        query = (
            sample_employee_row_query()
            .where(
                Employee.OrganizationID == organization_id
            )
            .order_by(
                *employee_order_by(),
            )
            .limit(limit)
        )
        employee_rows = await database_session.execute(query)
        employees = employee_rows.scalars().all()
        query = (
            select(Department)
            .options(
                joinedload(Department.organization)
            )
            .where(
                Department.OrganizationID == organization_id
            )
            .order_by(
                *departments_order_by(),
            )
        )
        department_rows = await database_session.execute(query)
        departments = department_rows.scalars().all()

        return await build_employee_tree(
            department_id=department_id,
            with_children=with_children,
            limit=limit,
            organization_employees=employees,
            organization_departments=departments
        )


async def get_employee_management(
        database_session: AsyncSession,
):
    async with database_session.begin():
        management = {
            '0a25e21b-2b95-11ee-910f-005056907da3': 1,
            'afaeac4d-4ad9-11e8-90f9-005056907da3': 2,
            '161daff4-88df-11ec-910b-005056907da3': 3,
            '2d87a6ae-e33e-11ed-910f-005056907da3': 4,
            '9eb1808a-52f7-11ef-9116-005056907da3': 5,
            'c2ea546f-f8d7-11ef-911f-005056907da3': 6,
            'c3b2c956-e853-11ee-9116-005056907da3': 7,
            '8c795353-8d4b-11ee-9112-005056907da3': 8,
            '6b7ee16f-8d4b-11ee-9112-005056907da3': 9,
            '33a5d619-3925-11ef-9116-005056907da3': 10,
            'c6fb58e9-2d33-11ef-9116-005056907da3': 11,
            '30940dd4-edb8-11ee-9116-005056907da3': 12,
            '3a398535-d089-11ee-9114-005056907da3': 14,
            '77400f5d-d205-11ed-910f-005056907da3': 15,
            'b3a7be17-7986-11ee-9112-005056907da3': 16,
            '18759196-dc75-11ee-9115-005056907da3': 17,
            'e56fd4f2-f804-11ee-9116-005056907da3': 18,
            'dd21a8cc-70d6-11e9-9105-005056907da3': 19,
            '863c7c7c-9d92-11ee-9112-005056907da3': 20,
            '145d695f-527a-11f0-9123-005056907da3': 21,
            '523a17e1-3d2e-11f0-9123-005056907da3': 22,
            '7658a13f-353c-11f0-9123-005056907da3': 23,
            'fb4c4019-e2b6-11ef-9119-005056907da3': 25,
            '104e4b1b-6e88-11ef-9116-005056907da3': 26,
            'f76196a4-42c5-11ec-910b-005056907da3': 29,
            '2eb1cb46-e981-11e8-90f2-0050569026ba': 1,
            '768f67b6-68dc-11f0-9124-005056907da3': 4,
        }
        query = (
            sample_employee_row_query()
            .where(
                and_(
                Employee.PositionID.in_(list(management.keys())),
                Employee.OrganizationID == 7842155505,
            )
            )
        )
        employee_rows = await database_session.execute(query)
        employees = employee_rows.scalars().all()
        employees = sorted(list(set(employees)), key=lambda employee: (management[employee.PositionID], employee.FullNameRus))
        query = select(Department).where(
            and_(
            Department.ID == '9c685cfe-e9a0-11e8-90f2-0050569026ba',
            Department.OrganizationID == 7842155505,
            )
        )
        department_row = await database_session.execute(query)
        department = department_row.scalar()
        return schemas.GetTreeEmployeeTableResponse(
            DepartmentID=department.ID,
            DepartmentName=department.Name,
            OrganizationID=department.OrganizationID,
            OrganizationName='АО «Газстройпром»',
            employees=employees,
            children=[],
        )


async def get_employee_detail(
        database_session: AsyncSession,
        employee_id: str,
        organization_id: str | int,
) -> schemas.GetEmployeeDetailResponse | None:
    async with database_session.begin():
        query = (
            sample_employee_detail_query()
            .where(
                Employee.ID == employee_id,
                Employee.OrganizationID == organization_id,
            )
        )
        employee_row = await database_session.execute(query)
        employee = employee_row.scalar()
        if not employee:
            return None

        assistants = [
            format_assistant_id(a, employee.ID) for a in employee.assistants if a.assistant
        ]

        managers = [
            format_assistant_id(m, employee.ID) for m in employee.managers if m.manager
        ]

        # Запрет на редактирование высших менеджеров и ведущих менеджеров
        is_edit_available = True if employee.CategoryID not in ['К002', 'К001'] else False

        edited_data = dict()
        if employee.edited_data:
            edited_data = {
                'WorkPlace': employee.edited_data.WorkPlace if employee.edited_data.WorkPlace else employee.WorkPlace,
                'Order': employee.edited_data.Order if employee.edited_data.Order else employee.Order,
                'Address': employee.edited_data.Address if employee.edited_data.Address else employee.Address,
                'MobilePhonePrivate': employee.edited_data.MobilePhonePrivate if employee.edited_data.MobilePhonePrivate else None,
            }

        # Получение внешнего номера сравнением внутреннего префикса
        if employee.TelephoneNumberCorp:
            query = select(PrefixPhone.ExternalNumber).where(int(employee.TelephoneNumberCorp[:2]) == PrefixPhone.Prefix)
            external_number_row = await database_session.execute(query)
            external_number = f'{external_number_row.scalar()} (доб. {employee.TelephoneNumberCorp[2:]})'
        else:
            external_number = None

        # Получение замещающих сотрудников
        query = (
            select(EmployeeSubstitute.SubstituteEmployeeID, EmployeeSubstitute.OrganizationID)
            .where(
                and_(
                    employee.ID == EmployeeSubstitute.EmployeeID,
                    employee.OrganizationID == EmployeeSubstitute.OrganizationID
                )
            )
        )
        substitute_employee_id_rows = await database_session.execute(query)
        substitute_employee_ids = substitute_employee_id_rows.fetchall()
        if substitute_employee_ids:
            conditions = [(Employee.ID == emp_id) & (Employee.OrganizationID == org_id) for emp_id, org_id in substitute_employee_ids]
            query = (
                select(Employee)
                .where(
                    or_(*conditions)
                )
            )
            substitute_employee_rows = await database_session.execute(query)
            substitute_employees = substitute_employee_rows.scalars()
            substitute_employees = [schemas.GetEmployeeShortInfoResponse.model_validate(emp, from_attributes=True) for emp in substitute_employees]
        else:
            substitute_employees = list()

        # Аналог дата-класса без строгой типизации,
        # позволяющий не определять атрибуты заранее
        # и совместимый с Pydantic-моделями.
        # В данной реализации служит временным хранилищем
        # неизменяемых атрибутов модели ответа
        class EmployeeAssistants(SimpleNamespace):
            pass

        # Формирование временной модели, для возможности
        # переопределить атрибуты
        wrapped = EmployeeAssistants(
            **{
                **{
                    key: getattr(employee, key)
                    for key in dir(employee)
                    if key not in [
                        'assistants',
                        'managers',
                        'WorkPlace',
                        'Order',
                        'Address',
                        'MobileNumberPersonal',
                        'isEditAvailable',
                        'substitute_employees'
                    ]
                },
                'assistants': assistants,
                'managers': managers,
                'isEditAvailable': is_edit_available,
                'ExternalNumber': external_number,
                'substitute_employees': substitute_employees,
                **edited_data,
            }
        )

        return schemas.GetEmployeeDetailResponse.model_validate(wrapped, from_attributes=True)


async def employee_search(
        database_session: AsyncSession,
        search_value: str,
        search_type: str,
        organizations: list[int] | None,
        search_limit: int,

):
    async with database_session.begin():
        query = sample_employee_row_query()

        match search_type:
            case 'fullName':
                query = (
                    query
                    .where(
                        func.replace(func.lower(Employee.FullNameRus), 'ё', 'е')
                        .like(f"%{normalize_search_value(search_value)}%"))
                )
            case 'phone':
                query = (
                    query
                    .where(Employee.TelephoneNumberCorp.like(f'%{normalize_search_value(search_value)}%'))
                )
            case 'email':
                query = (
                    query
                    .where(Employee.Email.like(f'%{normalize_search_value(search_value)}%'))
                )
            case 'position':
                query = (
                    query
                    .where(
                        func.replace(func.lower(Employee.PositionTitle), 'ё', 'е')
                        .like(f"%{normalize_search_value(search_value)}%"))
                    )
            case 'department':
                query = (
                    query
                    .join(Employee.department)
                    .where(
                        func.replace(func.lower(Department.Name), 'ё', 'е')
                        .like(f"%{normalize_search_value(search_value)}%"))
                )

        query = (
            query
            .order_by(
                *employee_order_by(),
            )
        )

        if organizations:
            query = (
                query
                .where(Employee.OrganizationID.in_(organizations))
            )

        if search_limit:
            query = query.limit(search_limit)

        employee_rows = await database_session.execute(query)
        employees = employee_rows.scalars().all()
        result = list()

        """
        Группировка сотрудников по компаниям и департаментам
        """
        cached_id = set()
        for employee in employees:
            if employee.ID in cached_id:
                continue

            organization_employees = list(filter(
                lambda item: item.organization.ID == employee.organization.ID,
                employees))

            organization_model_data = {
                'OrganizationID': employee.organization.ID,
                'OrganizationName': employee.organization.Name,
                'departments': list(),
            }

            for org_employee in organization_employees:
                if org_employee.ID in cached_id:
                    continue

                department_employees = list(filter(
                    lambda item: org_employee.department.ID == item.department.ID and
                                 org_employee.organization.ID == item.organization.ID,
                    employees))

                cached_id.update(
                    set(map(lambda item: item.ID, department_employees))
                )

                departments_model_data = {
                    'DepartmentID': org_employee.department.ID,
                    'DepartmentName': org_employee.department.Name,
                    'OrganizationID': org_employee.organization.ID,
                    'employees': [schemas.GetEmployeeTableResponse.model_validate(employee, by_name=True) for employee in department_employees]
                }

                organization_model_data['departments'].append(schemas.SearchEmployeeDepartment(**departments_model_data))

            result.append(schemas.SearchEmployeeResponse(**organization_model_data))
        return result


async def send_verification_code(
        database_session: AsyncSession,
        redis_verification_codes_client: redis.Redis,
        employee_id: str,
        organization_id: str | int,
):
    async with database_session.begin():
        query = (
            select(Employee)
            .where(
                Employee.ID == employee_id,
                Employee.OrganizationID == organization_id,
            )
        )
        employee_row = await database_session.execute(query)
        employee = employee_row.scalar()

        if not employee:
            raise app_exceptions.EmployeeNotFoundError(f'Не найден сотрудник с ID={employee_id} и OrganizationID={organization_id}')

        # Запрет на редактирование высших менеджеров и ведущих менеджеров
        if employee.CategoryID in ['К002', 'К001']:
            raise app_exceptions.EmployeeNotEditableError(f'Сотрудники с CategoryID={employee.CategoryID} недоступен для редактирования')

        if not employee.Email:
            raise app_exceptions.EmployeeWithoutEmailError(f'Сотрудники без Email недоступны для редактирования')

        is_code_exists = await redis_verification_codes_client.get(employee.Email)
        if is_code_exists:
            retry_after = await redis_verification_codes_client.ttl(employee.Email)
            retry_date = (datetime.now() + timedelta(seconds=int(retry_after))).strftime('%d.%m.%Y %H:%M:%S')
            headers = {
                    'Retry-After': str(retry_after),
                    'X-Rate-Limit-Limit': '1',
                    'X-Rate-Limit-Remaining': '0',
                    'X-Rate-Limit-Reset': str(retry_date)
                    }
            if is_code_exists == '0':
                raise app_exceptions.DailyEditLimitExceededError(headers=headers)
            else:
                raise app_exceptions.DailyVerificationLimitExceededError(headers=headers)


        verification_code = str(random.randrange(99999, 1000000))
        await redis_verification_codes_client.set(employee.Email, verification_code)
        email_text = get_verification_mail_template().replace('{{verification_code}}', verification_code)
        smtp_result = await async_send_email(
            email_text,
            'Код проверки',
            employee.Email
        )

        if smtp_result['success'] is True:
            return f'Письмо с кодом отправлено на {employee.Email}'
        else:
            raise app_exceptions.SendEmailError


async def edit_employee(
        database_session: AsyncSession,
        redis_verification_codes_client: redis.Redis,
        redis_cache_client: redis.Redis,
        verification_code: str,
        employee_id: str,
        organization_id: str | int,
        edited_data: dict,
):
    async with database_session.begin():
        query = (
            select(Employee)
            .where(
                Employee.ID == employee_id,
                Employee.OrganizationID == organization_id,
            )
        )
        employee_row = await database_session.execute(query)
        employee = employee_row.scalar()
        if not employee:
            raise app_exceptions.EmployeeNotFoundError

        # Запрет на редактирование высших менеджеров и ведущих менеджеров
        if employee.CategoryID in ['К002', 'К001']:
            raise app_exceptions.EmployeeNotEditableError

        employee_code = await redis_verification_codes_client.get(employee.Email)

        if employee_code == '0':
            retry_after = await redis_verification_codes_client.ttl(employee.Email)
            retry_date = (datetime.now() + timedelta(seconds=int(retry_after))).strftime('%d.%m.%Y %H:%M:%S')
            headers = {
                    'Retry-After': str(retry_after),
                    'X-Rate-Limit-Limit': '1',
                    'X-Rate-Limit-Remaining': '0',
                    'X-Rate-Limit-Reset': str(retry_date)
                    }
            raise app_exceptions.DailyEditLimitExceededError(headers=headers)

        elif verification_code != employee_code:
            raise app_exceptions.InvalidVerificationCodeError

        query = select(EditedEmployee).where(EditedEmployee.ID == employee.ID)
        edited_employee_row = await database_session.execute(query)
        edited_employee = edited_employee_row.scalar()

        if edited_employee:
            for key, value in edited_data.items():
                setattr(edited_employee, key, value)
        else:
            edited_employee = EditedEmployee(ID=employee_id, **edited_data)
            database_session.add(edited_employee)
        await database_session.commit()

        # Очистка кэша модального окна
        await redis_cache_client.delete(normalize_cache_key(f'/employee/detail?id={employee_id}&organizationId={organization_id}'))

        # Замена кода проверки отметкой о том,
        # что для сотрудника были изменены данные
        await redis_verification_codes_client.set(employee.Email, '0')


async def get_employee_birthday(
        database_session: AsyncSession
):
    async with database_session.begin():
        current_date = date.today()
        result = list()
        for _ in range(11):
            query = (
                sample_employee_row_query()
                .where(
                    Employee.Birthday.is_not(None),
                    Employee.Birthday.contains(current_date.strftime('-%m-%d')),
                )
                .order_by(
                    Organization.Order
                )
            )
            employee_rows = await database_session.execute(query)
            employees = employee_rows.scalars().all()
            result.append(
                schemas.GetEmployeeBirthdayDateGroupResponse(
                    date=current_date,
                    employees=[schemas.GetEmployeeBirthdaysResponse.model_validate(employee) for employee in employees]
                )
            )
            current_date = current_date + timedelta(days=1)

        return result


async def get_employee_image(
        employee_id: str,
        organization_id: str | int,
        photo_size: int,
        database_session: AsyncSession,
):
    query = (
        sample_employee_row_query()
        .where(
            Employee.ID == employee_id,
            Employee.OrganizationID == organization_id,
        )
    )
    employee_row = await database_session.execute(query)
    employee = employee_row.scalar()
    if not employee:
        raise app_exceptions.EmployeeNotFoundError

    statuses = await get_status_images(employee)
    achievements = await get_achievement_images(employee)
    photo_urls = await get_photo_urls(employee, photo_size)
    return schemas.GetEmployeeImageResponse.model_validate(
        {
            'achievements': [schemas.EmployeeAchievement.model_validate(item) for item in achievements],
            'statuses': [schemas.EmployeeStatus.model_validate(item) for item in statuses],
            'photo': photo_urls
        }
    )


async def edit_employee_orders(
        database_session: AsyncSession,
        redis_cache_client: redis.Redis,
        organization_id: int,
        department_id: str,
        sorted_employees: list[str],
):
    async with database_session.begin():
        query = (
            select(Employee)
            .where(
                and_(
                    active_employee_filter(),
                    Employee.OrganizationID == organization_id,
                    Employee.DepartmentID == department_id,
                    Employee.ID.in_(sorted_employees),
                )
            )
        )
        employee_rows = await database_session.execute(query)
        employees = list(employee_rows.scalars())
        employees_ids = set(map(lambda employee: employee.ID, employees))

        if len(set(sorted_employees)) > len(employees_ids):
            error_ids = set(sorted_employees) ^ employees_ids
            raise app_exceptions.EmployeeNotFoundError('Не найдены сотрудники с ID: ' + ', '.join(error_ids))

        change_objects_order(employees, sorted_employees)

        # Очистка кэша всех родительских подразделение
        query = (
            select(Department.ID, Department.ParentID, Department.Level)
            .where(
                Department.OrganizationID == organization_id
            )
        )
        organization_departments_rows = await database_session.execute(query)
        organization_departments = organization_departments_rows.all()
        cache_delete_tasks = list()
        current_department = next(filter(lambda dep: dep.ID == department_id, organization_departments))
        while True:
            task = redis_cache_client.delete(normalize_cache_key(f'/employee?departmentId={current_department.ID}&organizationId={organization_id}'))
            cache_delete_tasks.append(task)
            try:
                current_department = next(filter(lambda dep: dep.ID == current_department.ParentID and
                                                                dep.Level != 0, organization_departments))
            except StopIteration:
                break

        await asyncio.gather(*cache_delete_tasks)
        await database_session.commit()


async def get_all_employees_count(database_session: AsyncSession):
    async with database_session.begin():
        query = (
            select(func.count(func.distinct(Employee.ID)))
            .select_from(Employee)
            .where(active_employee_filter())
        )
        employees_count = await database_session.execute(query)
        return employees_count.scalar_one()