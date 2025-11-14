from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from app.config import settings
from app.db.models import Base
import asyncio

engine = create_async_engine(
    settings.database_url,
    echo=False,
)


async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)


async def init_db():
    """
    Asynchronous function to initialize the database
    and create all tables.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_session() -> AsyncSession:
    """
    Dependency function to get an async database session.
    This will be used in handlers.
    """
    async with async_session_factory() as session:
        yield session