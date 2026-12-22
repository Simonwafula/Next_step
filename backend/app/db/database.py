import logging
import os

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from ..core.config import settings

logger = logging.getLogger(__name__)

# Use centralized settings for DATABASE_URL
DATABASE_URL = settings.DATABASE_URL

# Support async engines when DATABASE_URL indicates an async dialect
if "+async" in DATABASE_URL or DATABASE_URL.startswith("sqlite+aiosqlite"):
    from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

    engine = create_async_engine(DATABASE_URL, future=True)
    SessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    USE_ASYNC = True
else:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    USE_ASYNC = False

# If using SQLite for tests, create all tables automatically to avoid requiring
# a running Postgres instance or separate migrations step.
if DATABASE_URL.startswith("sqlite"):
    try:
        from .models import Base  # noqa: F401

        Base.metadata.create_all(bind=engine)
    except Exception:
        import traceback

        traceback.print_exc()
        # If model import or create_all fails for any reason, surface the error
        # to aid debugging (tests will still proceed but with missing tables).


def _is_sqlite_url(url: str | None = None) -> bool:
    return (url or DATABASE_URL).startswith("sqlite")


def _startup_create_all_enabled() -> bool:
    """SQLite tests/dev use create_all; Postgres schema is owned by Alembic.

    Production (PostgreSQL) must evolve schema via ``alembic upgrade heads``.
    ``NEXTSTEP_STARTUP_CREATE_ALL=1`` is an explicit development escape hatch.
    """
    if _is_sqlite_url():
        return True
    return os.getenv("NEXTSTEP_STARTUP_CREATE_ALL", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def init_db():
    if not _startup_create_all_enabled():
        dialect = DATABASE_URL.split(":", 1)[0] if ":" in DATABASE_URL else DATABASE_URL
        logger.info(
            "Startup create_all skipped for %s; run Alembic migrations "
            "(alembic -c backend/alembic.ini upgrade heads).",
            dialect,
        )
        return

    if not _is_sqlite_url():
        logger.warning(
            "NEXTSTEP_STARTUP_CREATE_ALL enabled; creating missing tables at startup "
            "instead of using Alembic migrations."
        )
        with engine.connect() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
            conn.commit()
    # Create tables
    from .models import Base  # noqa

    Base.metadata.create_all(bind=engine)


class _HybridResult:
    def __init__(self, result):
        self._result = result

    def __await__(self):
        async def _wrap():
            return self._result

        return _wrap().__await__()

    def __getattr__(self, item):
        return getattr(self._result, item)


class _HybridSession:
    def __init__(self, sync_session):
        self._session = sync_session

    def execute(self, *args, **kwargs):
        return _HybridResult(self._session.execute(*args, **kwargs))

    def commit(self):
        return _HybridResult(self._session.commit())

    def rollback(self):
        return _HybridResult(self._session.rollback())

    def close(self):
        return _HybridResult(self._session.close())

    # refresh/get/flush are awaited by async-style routes (e.g. beta signup);
    # without these wrappers the await raised after the commit had succeeded.
    def refresh(self, *args, **kwargs):
        return _HybridResult(self._session.refresh(*args, **kwargs))

    def get(self, *args, **kwargs):
        return _HybridResult(self._session.get(*args, **kwargs))

    def flush(self, *args, **kwargs):
        return _HybridResult(self._session.flush(*args, **kwargs))

    def __getattr__(self, item):
        return getattr(self._session, item)


async def get_db():
    """Async generator that yields a Session compatible with sync + async usage.

    Some tests use `async for db in get_db()` and `await db.execute(...)`,
    while the API code expects sync-style `db.execute(...)`. The hybrid wrapper
    supports both without forcing async engines.
    """

    # Ensure tables exist for SQLite in this process before yielding session
    if DATABASE_URL.startswith("sqlite"):
        try:
            from .models import Base  # noqa: F401

            Base.metadata.create_all(bind=engine)
        except Exception:
            pass

    # If configured to use real async sessions, yield an AsyncSession directly
    if USE_ASYNC:
        # SessionLocal is configured to return AsyncSession instances
        async with SessionLocal() as async_db:
            try:
                yield async_db
            finally:
                await async_db.close()

    # Otherwise, provide a hybrid wrapper around sync Session
    db = SessionLocal()
    try:
        yield _HybridSession(db)
    finally:
        db.close()
