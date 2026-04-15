from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

# Application engine (subject to RLS)
engine = create_async_engine(settings.DATABASE_URL, echo=False, pool_size=20, max_overflow=10)

# Admin engine (bypasses RLS — used only for migrations)
admin_engine = create_async_engine(settings.ADMIN_DATABASE_URL, echo=False)

async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession]:
    async with async_session_factory() as session:
        yield session
