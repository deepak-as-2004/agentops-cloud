import sys
import asyncio
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import Text
from sqlalchemy.types import UserDefinedType
from app.config import get_settings


class VectorType(UserDefinedType):
    """Custom SQLAlchemy type for pgvector VECTOR columns."""
    cache_ok = True

    def __init__(self, dim: int = 768):
        self.dim = dim

    def get_col_spec(self):
        return f"VECTOR({self.dim})"

    def bind_expression(self, bindvalue):
        return bindvalue

    def result_processor(self, dialect, coltype):
        def process(value):
            if value is None:
                return None
            if isinstance(value, str):
                # pgvector returns '[1,2,3]' format
                return [float(x) for x in value.strip('[]').split(',')]
            return value
        return process

    def bind_processor(self, dialect):
        def process(value):
            if value is None:
                return None
            if isinstance(value, (list, tuple)):
                return '[' + ','.join(str(float(x)) for x in value) + ']'
            return value
        return process


class Base(DeclarativeBase):
    pass


settings = get_settings()

connect_args = {}
if settings.DB_SSL_REQUIRE:
    connect_args["sslmode"] = "require"

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_timeout=settings.DB_POOL_TIMEOUT,
    pool_pre_ping=True,
    connect_args=connect_args,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
