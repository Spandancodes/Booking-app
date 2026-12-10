import asyncio
import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock
import pytest
from app.core.testing import require_test_database

# Fail closed instead of silently skipping the mandatory PostgreSQL suite.
TEST_URL = require_test_database(os.environ.get("TEST_DATABASE_URL", ""))
os.environ.update(DATABASE_URL=TEST_URL, APP_ENV="test", JWT_SECRET="test-only-secret-with-more-than-32-characters", GOOGLE_CLIENT_ID="", GOOGLE_CLIENT_SECRET="")
from app.core.config import settings
settings.cache_clear()
from app.db.session import engine, Session
from app.main import app, attempts
from sqlalchemy import text
from httpx import AsyncClient, ASGITransport

async def migration(target):
    process = await asyncio.create_subprocess_exec(sys.executable, "-m", "alembic", target[0], *target[1:], cwd=Path(__file__).resolve().parents[1], env={**os.environ, "DATABASE_URL":TEST_URL})
    assert await process.wait() == 0

@pytest.fixture
async def client(monkeypatch):
    # Check the actual engine too: environment validation alone is insufficient.
    require_test_database(str(engine.url))
    async with engine.begin() as connection:
        # Dedicated *_test database only. Reset schema to exercise migration from scratch.
        await connection.execute(text("DROP SCHEMA public CASCADE"))
        await connection.execute(text("CREATE SCHEMA public"))
    await engine.dispose()
    await migration(("upgrade", "head"))
    # Existing hand-built fixtures create roles themselves; keep migration tests separate.
    async with engine.begin() as connection:
        for table in ("role_permissions", "roles", "permissions"):
            await connection.execute(text("DELETE FROM " + table))
    attempts.clear()
    smtp=AsyncMock()
    monkeypatch.setattr("app.modules.auth.service.aiosmtplib.send",smtp)
    app.state.test_smtp=smtp
    async with AsyncClient(transport=ASGITransport(app=app),base_url="http://test") as value:
        yield value
    await engine.dispose()

@pytest.fixture
async def db():
    async with Session.begin() as connection:
        yield connection
