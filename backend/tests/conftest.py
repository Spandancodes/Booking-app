"""Unit collection needs no engine; only DB fixtures perform destructive work."""
import asyncio
import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock
import pytest
import pytest_asyncio
from app.core.testing import require_test_database

TEST_URL = os.environ.get("TEST_DATABASE_URL")
if TEST_URL:
    require_test_database(TEST_URL)
# Ignore development DATABASE_URL, including during collection of mixed suites.
# The non-listening placeholder permits pure unit configuration, never DB cleanup.
os.environ.update(DATABASE_URL=TEST_URL or "postgresql+asyncpg://unit:unit@127.0.0.1:1/not_configured_test",
                  APP_ENV="test", JWT_SECRET="test-only-secret-with-more-than-32-characters",
                  GOOGLE_CLIENT_ID="", GOOGLE_CLIENT_SECRET="")

async def migration(target):
    require_test_database(TEST_URL or "")
    process=await asyncio.create_subprocess_exec(sys.executable,"-m","alembic",*target,
        cwd=Path(__file__).resolve().parents[1],env={**os.environ,"DATABASE_URL":TEST_URL})
    assert await process.wait()==0

@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def migrated_database():
    # One suite, one isolated database. No xdist/parallel pytest processes.
    require_test_database(TEST_URL or "")
    from app.db.session import engine
    from sqlalchemy import text
    if engine.url != __import__("sqlalchemy").engine.make_url(TEST_URL):
        raise RuntimeError("Application engine does not target TEST_DATABASE_URL")
    async with engine.connect() as db:
        actual = await db.scalar(text("SELECT current_database()"))
        assert actual == engine.url.database and actual.endswith("_test")
        await db.rollback()
    await engine.dispose()
    await migration(("downgrade","base"))
    await migration(("upgrade","head"))
    # Snapshot the actual migrated catalog once. Restore it between tests even
    # when a platform administrator has modified or removed a seed category.
    from app.db.models import Category
    from sqlalchemy import select
    async with engine.connect() as db:
        catalog = [dict(row) for row in (await db.execute(select(Category.__table__))).mappings()]
    await engine.dispose()
    yield catalog
    await engine.dispose()

async def clean_business_data(catalog):
    from app.db.base import Base
    from app.db.session import engine
    import app.db.models
    from sqlalchemy import text
    keep={"genres","roles","permissions","role_permissions"}
    tables=[table.name for table in Base.metadata.sorted_tables if table.name not in keep]
    async with engine.begin() as db:
        await db.execute(text("TRUNCATE " + ",".join('"'+t+'"' for t in tables) + " CASCADE"))
        if catalog:
            await db.execute(app.db.models.Category.__table__.insert(),catalog)
    await engine.dispose()

@pytest.fixture
async def client(migrated_database,monkeypatch,request):
    from app.main import app, attempts
    from app.db.session import engine
    from httpx import AsyncClient, ASGITransport
    await clean_business_data(migrated_database)
    attempts.clear()
    smtp=AsyncMock()
    monkeypatch.setattr("aiosmtplib.send",smtp)
    app.state.test_smtp=smtp
    try:
        async with AsyncClient(transport=ASGITransport(app=app),base_url="http://test") as value:
            yield value
    finally:
        if request.node.get_closest_marker("migration"):
            await engine.dispose()
            await migration(("upgrade","head"))
        await clean_business_data(migrated_database)
        await engine.dispose()

def pytest_collection_modifyitems(items):
    """Exactly one primary layer makes ordered category runs non-overlapping."""
    for item in items:
        name=item.originalname or item.name
        if "/unit/" in str(item.path): category="unit"
        elif "migration" in name: category="migration"
        elif "test_storage.py" in str(item.path): category="storage"
        elif "test_configuration_api.py" in str(item.path): category="api"
        elif "constraints" in str(item.path): category="database"
        elif any(word in name for word in ("concurrent","serializes")): category="concurrency"
        elif "test_discovery_api.py" in str(item.path) and name in {"test_relevance_matrix","test_combined_location_and_pages","test_topic_interest_and_strict_validation","test_judgments","test_personas","test_combined_context"}: category="api"
        elif any(file in str(item.path) for file in ("test_integration.py", "test_api_contracts.py", "test_event_api.py","test_artists.py", "test_lifecycle_api.py")): category="api"
        else: category="security"
        item.add_marker(getattr(pytest.mark,category))
        item.user_properties.append(("case_id",item.nodeid))

@pytest.fixture
async def tenants(client):
    from tenant_fixtures import build_tenants
    return await build_tenants()
