import ssl
from collections.abc import AsyncIterator

from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def parse_database_url(raw: str) -> tuple[URL, dict]:
    url = make_url(raw).set(drivername="postgresql+asyncpg")
    sslmode = url.query.get("sslmode")
    url = url.difference_update_query(["sslmode", "channel_binding"])
    if sslmode is None:
        return url, {}
    if sslmode in ("verify-ca", "verify-full"):
        return url, {"ssl": ssl.create_default_context()}
    return url, {"ssl": sslmode}


database_url, connect_args = parse_database_url(get_settings().database_url)
engine = create_async_engine(
    database_url,
    connect_args=connect_args,
    pool_size=10,
    max_overflow=10,
    pool_pre_ping=True,
    pool_recycle=300,
)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session
