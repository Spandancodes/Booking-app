from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.core.config import settings
# Bound integration-test lock waits so concurrency regressions fail, not hang.
_test_options = {"server_settings": {"statement_timeout": "15000", "lock_timeout": "10000"}} if settings().app_env == "test" else {}
engine = create_async_engine(settings().database_url, pool_pre_ping=True, connect_args=_test_options)
Session = async_sessionmaker(engine, expire_on_commit=False)
async def session():
    async with Session() as db:
        async with db.begin():
            yield db
