"""Destructive test operations must validate the actual connection target."""
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

def require_test_database(url: str) -> str:
    try:
        target = make_url(url)
    except ArgumentError as exc:
        raise RuntimeError("A dedicated TEST_DATABASE_URL is required") from exc
    if target.drivername != "postgresql+asyncpg" or not target.database or not target.database.endswith("_test"):
        raise RuntimeError("Refusing test operation: async PostgreSQL database must end in _test")
    return url
