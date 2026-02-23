from sqlalchemy import false, or_, Select, select, and_
from sqlalchemy.orm import joinedload

from src.database import (
    Employee,
    Department,
    Category,
    Position,
    Assistant,
    Organization,
)


def active_employee_filter():
    """
    Фильтр активных сотрудников
    """
    return and_(
        or_(Employee.Fired == false(), Employee.Fired.is_(None)),
        or_(Employee.Invisible == false(), Employee.Invisible.is_(None)),
        or_(Employee.CategoryID.not_in(['К004', 'К006']), Employee.position.has(Position.forced_display == True)),
    )


def employee_order_by():
    """
    Порядок сортировки сотрудников
    """
    return  (
            Organization.Order,
            Department.Order,
            Category.Order,
            Position.Order,
            Employee.Order,
            Employee.FullNameRus,
        )


def departments_order_by():
    """
    Порядок сортировки департаментов
    """
    return (
        Department.Order,
        Department.Name,
    )


def sample_employee_row_query() -> Select:
    """
    Шаблонный запрос для получения сотрудников и их связями с департаментом и компанией
    """
    return (
        select(Employee)
        .options(
            joinedload(Employee.department),
            joinedload(Employee.organization),
            joinedload(Employee.category),
            joinedload(Employee.position),
            joinedload(Employee.achievements),
        )
        .join(Employee.organization)
        .join(Employee.department)
        .join(Employee.category)
        .join(Employee.position)
        .where(
            active_employee_filter(),
        )
    )


def sample_employee_detail_query() -> Select:
    return (
        select(Employee)
        .options(
            joinedload(Employee.department),
            joinedload(Employee.organization),
            joinedload(Employee.category),
            joinedload(Employee.position),
            joinedload(Employee.edited_data),
            joinedload(Employee.achievements),

            # Явная загрузка информации о менеджерах
            joinedload(Employee.managers).joinedload(Assistant.assistant).load_only(
                Employee.FullNameRus,
                Employee.OrganizationID
            ),
            joinedload(Employee.managers).joinedload(Assistant.manager).load_only(
                Employee.FullNameRus,
                Employee.OrganizationID
            ),

            # Явная загрузка информации о помощниках
            joinedload(Employee.assistants).joinedload(Assistant.assistant).load_only(
                Employee.FullNameRus,
                Employee.OrganizationID
            ),
            joinedload(Employee.assistants).joinedload(Assistant.manager).load_only(
                Employee.FullNameRus,
                Employee.OrganizationID
            ),
        )
        .join(Employee.organization)
        .join(Employee.department)
        .join(Employee.category)
        .join(Employee.position)
    )
