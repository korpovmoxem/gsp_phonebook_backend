from typing import List, Dict, Optional, Iterable
from collections import defaultdict
import json
from time import perf_counter

from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession
import redis.asyncio as redis

from src.database import (
    Organization,
    Department,
    Employee
)
from . import schemas
from src.utils.sql import (
    active_employee_filter,
    departments_order_by,
)
from src.utils.funcs import change_objects_order, normalize_cache_key
from src.utils.exceptions import OrganizationNotFoundError, DepartmentNotFoundError


class TreeIdGenerator:
    """
    Генератор ID для дерева организаций
    Сохраняет привязку tree_id: структурная единица в self.id_collection,
    которая пишется в кэш и используется для формирования ссылок с состоянием на фронтенде
    """

    def __init__(self):
        self.id_collection = dict()
        self.counter = 0

    def __iter__(self):
        return self

    def __next__(self) -> int:
        self.counter += 1
        return self.counter

    def get_id_and_save_state(self, department_id: str, organization_id: int | str) -> int:
        tree_id = self.__next__()
        key = f'{organization_id}:{department_id}'
        self.id_collection[key] = tree_id
        return tree_id


def group_departments_by_parent(departments: Iterable[Department]) -> Dict[str, List[Department]]:
    """Группирует департаменты по ParentID для удобства построения дерева."""
    department_map = defaultdict(list)
    for dep in departments:
        department_map[dep.ParentID].append(dep)
    return department_map


tree_id_generator = TreeIdGenerator()


def build_department_subtree(
    nodes: List[Department],
    department_map: Dict[str, List[Department]],
    custom_keywords: Optional[List[str]] = None,
) -> List[schemas.GetOrganizationTreeChildrenResponse]:
    """
    Рекурсивно строит дерево подразделений.
    """
    if custom_keywords is None:
        custom_keywords = ["Филиал", "Обособленное подразделение", "ОП"]

    custom_groups = {
        keyword: schemas.GetOrganizationTreeChildrenResponse(
            Name=keyword,
            children=[],
        )
        for keyword in custom_keywords
    }

    subtree = []

    for node in sorted(nodes, key=lambda x: x.Level):
        current_id = tree_id_generator.get_id_and_save_state(node.ID, node.OrganizationID)

        child_nodes = department_map.get(node.ID, [])
        children = build_department_subtree(child_nodes, department_map, custom_keywords)

        validated = schemas.GetOrganizationTreeChildrenResponse.model_validate(node, by_name=True)
        validated.TreeID = current_id
        validated.children = children

        matched = False
        for keyword in custom_keywords:
            if keyword in validated.Name:
                custom_groups[keyword].children.append(validated)
                matched = True
                break

        if not matched:
            subtree.append(validated)

    # Добавляем сгруппированные элементы как отдельные узлы
    for group in custom_groups.values():
        if group.children:
            group.TreeID = next(tree_id_generator)
            subtree.append(group)

    return subtree


async def get_organization(database_session: AsyncSession):
    async with database_session.begin():
        query = (
            select(Organization)
            .where(Organization.employees.any(active_employee_filter()))
            .order_by(Organization.Order)
        )
        result = await database_session.execute(query)
        organizations = result.scalars().all()
        return [
            schemas.GetOrganizationResponse.model_validate(org, by_name=True)
            for org in organizations
        ]


async def get_organization_tree(
        database_session: AsyncSession,
        redis_cache_client: redis.Redis,
):
    async with database_session.begin():
        # Получаем организации с активными сотрудниками
        query = (
            select(Organization)
            .where(Organization.employees.any(active_employee_filter()))
            .order_by(Organization.Order)
        )
        organizations_result = await database_session.execute(query)
        organizations = organizations_result.scalars().all()

        # Подзапрос для подсчета сотрудников
        employee_count_query = (
            select(func.count(Employee.ID))
            .where(
                and_(
                    Employee.DepartmentID == Department.ID,
                    Employee.OrganizationID == Department.OrganizationID,
                    active_employee_filter()
                )
            )
            .scalar_subquery()  # Преобразование к скалярному подзапросу
        )

        # Получаем все департаменты, исключая фиктивные корневые + количество сотрудников в департаменте
        query = (
            select(Department, employee_count_query.label('employee_count'))
            .where(Department.ParentID != "00000000-0000-0000-0000-000000000000")
            .order_by(
                *departments_order_by(),
            )
        )
        departments_result = await database_session.execute(query)
        rows = departments_result.all()
        # Удаление пустых департаментов (без сотрудников и без дочерних элементов)
        departments = list()
        department_from_rows = list(map(lambda row: row[0], rows))
        max_department_level = max(map(lambda department: department.Level, department_from_rows))

        for level in range(max_department_level, 0, -1):
            current_level_rows = list(filter(lambda row: row[0].Level == level, rows))
            for department, employee_count in current_level_rows:
                if employee_count == 0:
                    # Поиск дочерних департаментов среди уже отфильтрованных от пустых на прошлом уровне вложенности
                    if not list(filter(lambda child_department: child_department.ParentID == department.ID, departments)):
                        continue
                departments.append(department)

        # Группируем департаменты по ParentID
        department_map = group_departments_by_parent(departments)

        # Подготавливаем дерево организаций
        organization_tree = []
        for org in organizations:
            root_deps = [
                d for d in departments
                if str(d.OrganizationID) == str(org.ID) and d.Level == 1
            ]

            # Генерируем дерево для текущей организации
            children = build_department_subtree(root_deps, department_map)

            # Валидируем и добавляем TreeID
            org_model = schemas.GetOrganizationTreeRootResponse.model_validate(org, by_name=True)
            org_model.TreeID = next(tree_id_generator)
            org_model.children = children

            organization_tree.append(org_model)

        tree_id_collection = tree_id_generator.id_collection
        await redis_cache_client.set('tree_id_collection', json.dumps(tree_id_collection))
        return organization_tree


async def edit_organization_order(
        database_session: AsyncSession,
        redis_cache_client: redis.Redis,
        sorted_organizations: list,
):
    async with database_session.begin():
        query = select(Organization)
        organization_rows = await database_session.execute(query)
        organizations = list(organization_rows.scalars())
        organizations_ids = {organization.ID for organization in organizations}

        if len(set(sorted_organizations)) > len(organizations_ids):
            error_ids = set(sorted_organizations) ^ organizations_ids
            raise OrganizationNotFoundError('Не найдены организации с ID: ' + ', '.join(error_ids))

        change_objects_order(organizations, sorted_organizations)
        await redis_cache_client.delete('/organization/tree')
        await database_session.commit()


async def edit_department_order(
        session: AsyncSession,
        redis_cache_client: redis.Redis,
        organization_id: int,
        parent_department_id: str,
        sorted_departments: list,
):
    async with session.begin():
        query = (
            select(Department)
            .where(
                and_(
                    Department.OrganizationID == organization_id,
                    Department.ParentID == parent_department_id,
                )
            )
        )
        department_rows = await session.execute(query)
        departments = list(department_rows.scalars())
        departments_ids = {department.ID for department in departments}

        if len(set(sorted_departments)) > len(departments_ids):
            error_ids = set(sorted_departments) ^ departments_ids
            raise DepartmentNotFoundError('Не найдены подразделения с ID: ' + ', '.join(error_ids))

        change_objects_order(departments, sorted_departments)
        await redis_cache_client.delete('/organization/tree')
        await redis_cache_client.delete(normalize_cache_key(f'/employee?organizationId={organization_id}&departmentId={parent_department_id}'))
        await session.commit()
