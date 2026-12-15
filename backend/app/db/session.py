from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.core.config import settings
# Bound integration-test lock waits so concurrency regressions fail, not hang.
_test_options = {"server_settings": {"statement_timeout": "15000", "lock_timeout": "10000"}} if settings().app_env == "test" else {}
engine = create_async_engine(settings().database_url, hide_parameters=True, pool_pre_ping=True, connect_args=_test_options)
Session = async_sessionmaker(engine, expire_on_commit=False)
async def session():
    async with Session() as db:
        cleanup = "staged"
        try:
            async with db.begin():
                yield db
                # Commit acknowledgement can be lost. On that uncertain path
                # retain both keys for offline reconciliation.
                cleanup = None
            cleanup = "retire"
        finally:
            for store,key in db.info.get(cleanup, []):
                try:
                    store.remove(key)
                except OSError:
                    import logging
                    logging.getLogger(__name__).warning("Media reconciliation required")
