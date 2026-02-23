from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from src.database import (
    ExternalPhonebook
)
from . import schemas

async def get_external_phonebook(database_session: AsyncSession):
    async with database_session.begin():
        query = select(ExternalPhonebook).order_by(ExternalPhonebook.Order)
        result = await database_session.execute(query)
        phonebooks = result.scalars().all()
        return [schemas.GetExternalPhonebookResponse.model_validate(ph, by_name=True) for ph in phonebooks]