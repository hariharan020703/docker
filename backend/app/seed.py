from sqlalchemy import func, insert, select, text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.db import Base
from app.models import Doctor

SAMPLE_DOCTORS = [
    {"name": "Dr. Ananya Rao", "specialty": "General Medicine", "room": "Room 1"},
    {"name": "Dr. Vikram Iyer", "specialty": "Paediatrics", "room": "Room 2"},
    {"name": "Dr. Meera Nair", "specialty": "Dermatology", "room": "Room 3"},
]


async def init_db(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(text("SELECT pg_advisory_xact_lock(727401)"))
        await conn.run_sync(Base.metadata.create_all)
        if not await conn.scalar(select(func.count()).select_from(Doctor)):
            await conn.execute(insert(Doctor), SAMPLE_DOCTORS)
