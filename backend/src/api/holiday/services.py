from datetime import datetime

from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import (
    Holiday
)
from . import schemas


async def get_holiday(database_session: AsyncSession):
    async with database_session.begin():
        current_date = datetime.now()
        query = (
            select(Holiday)
            .where(
                or_(

                    # Не пересекает новый год
                    and_(
                        current_date.month >= Holiday.StartMonth,
                        current_date.day >= Holiday.StartDay,
                        current_date.month <= Holiday.EndMonth,
                        current_date.day <= Holiday.EndDay
                    ),

                    # Пересекает новый год
                    and_(
                        Holiday.StartMonth > Holiday.EndMonth,
                        or_(
                            and_(
                                current_date.month <= Holiday.EndMonth,
                                current_date.day <= Holiday.EndDay,
                            ),
                            and_(
                                current_date.month >= Holiday.StartMonth,
                                current_date.day >= Holiday.StartDay,
                            )
                        )
                    )
                )
            )
        )
        holiday_rows = await database_session.execute(query)
        holiday = holiday_rows.scalar()
        if holiday:
            return schemas.GetHolidayResponse.model_validate(holiday, from_attributes=True)