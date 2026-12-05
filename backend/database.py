
import anyio

from sqlalchemy import create_engine, text
from sqlalchemy.orm import (
    DeclarativeBase,
    sessionmaker,
)

from backend.config import settings


engine = create_engine(
    settings.database_url,
    pool_size=settings.database_pool_size,
    max_overflow=settings.database_max_overflow,
    pool_timeout=settings.database_pool_timeout,
    pool_pre_ping=True,
    echo=False,
)


SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


async def get_db():
    db = SessionLocal()

    try:
        yield db

    finally:
        with anyio.CancelScope(shield=True):
            await anyio.to_thread.run_sync(
                db.close,
                limiter=anyio.CapacityLimiter(1),
            )


def check_database_connection():
    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT 1")
        )

        return result.scalar() == 1
