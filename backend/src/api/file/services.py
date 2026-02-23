from datetime import datetime
from io import BytesIO
import json
import base64

from sqlalchemy import and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
import openpyxl
from icalendar import Calendar, Event, vCalAddress
import redis.asyncio as redis

from src.database import Employee
from src.api.employee.schemas import (
    EmployeeField,
    GetEmployeeDetailResponse,
)
from src.api.file import schemas as file_schemas
from src.utils.sql import (
    sample_employee_row_query,
    employee_order_by,
    sample_employee_detail_query,
)
from src.api.file.schemas import FileMetadata


async def create_employee_report(
        redis_cache_client: redis.Redis,
        database_session: AsyncSession,
        fields: list | None,
        file_key: str,
        file_metadata: FileMetadata,
        employee_filters: list[file_schemas.FileEmployeeFilter] | None = None,
        department_filters: list[file_schemas.FileDepartmentEmployeeFilters] | None = None,
):
    async with database_session.begin():
        query_filters = list()
        if employee_filters:
            for f in employee_filters:
                query_filters.append(
                    and_(
                        Employee.OrganizationID == f.organizationId,
                        Employee.ID.in_(f.employees)
                    )
                )
        query = (
            sample_employee_detail_query()
            .where(
                or_(
                    *query_filters
                )
            )
            .order_by(*employee_order_by())
        )
        employee_rows = await database_session.execute(query)
        employees = employee_rows.scalars().unique().all()

        workbook = openpyxl.Workbook()
        sheet = workbook.active

        if fields:
            report_field_titles = [f.value for f in EmployeeField if f.name in fields]
            report_field_names = [f.name for f in EmployeeField if f.name in fields]
        else:
            report_field_titles = [f.value for f in EmployeeField]
            report_field_names = [f.name for f in EmployeeField]
        sheet.append(report_field_titles)
        allowed_attrs = [
            key for key, value in GetEmployeeDetailResponse.model_fields.items()
            if value.alias in report_field_names
        ]

        employee_models = [GetEmployeeDetailResponse.model_validate(e, by_name=True) for e in employees]

        for employee in employee_models:
            sorted_employee_attrs = [employee.__dict__[key] for key in allowed_attrs]
            sheet.append(sorted_employee_attrs)

        for prop in workbook.properties.__dict__:
            if prop in file_metadata.__dict__:
                workbook.properties.__dict__[prop] = file_metadata.__dict__[prop]

        buffer = BytesIO()
        workbook.save(buffer)
        buffer.seek(0)

        data = {
            'content': base64.b64encode(buffer.read()).decode(),
            'content_type': file_schemas.FileResponseMetadata.XLSX.value['content_type'],
            'headers': file_schemas.FileResponseMetadata.XLSX.value['headers'],
            'media_type': file_schemas.FileResponseMetadata.XLSX.value['media_type']
        }

        await redis_cache_client.set(file_key, json.dumps(data))


async def create_calendar_meeting(
        redis_cache_client: redis.Redis,
        database_session: AsyncSession,
        file_key: str,
        employee_filters: list[file_schemas.FileEmployeeFilter] | None = None,
        department_filters: list[file_schemas.FileDepartmentEmployeeFilters] | None = None,
):
    async with database_session.begin():
        query_filters = list()
        if employee_filters:
            for f in employee_filters:
                query_filters.append(
                    and_(
                        Employee.OrganizationID == f.organizationId,
                        Employee.ID.in_(f.employees)
                    )
                )
        query = (
            sample_employee_row_query()
            .where(
                or_(
                    *query_filters
                )
            )
        )
        employee_rows = await database_session.execute(query)
        employees = employee_rows.scalars()

        calendar = Calendar()
        calendar.add('prodid', '-//ГСП//phonebook//EN')
        calendar.add('version', '2.0')

        event = Event()
        event.add('uid', str(int(datetime.now().timestamp())) + '@phonebook.gsprom.ru')

        for employee in employees:
            attendee = vCalAddress(employee.Email)
            event.add('attendee', attendee)

        calendar.add_component(event)

        data = {
            'content': calendar.to_ical().decode('utf-8'),
            'content_type': file_schemas.FileResponseMetadata.ICS.value['content_type'],
            'headers': file_schemas.FileResponseMetadata.ICS.value['headers'],
            'media_type': file_schemas.FileResponseMetadata.ICS.value['media_type']
        }

        await redis_cache_client.set(file_key, json.dumps(data))