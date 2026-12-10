import os
import tempfile
from pathlib import Path

import httpx
import pytest_asyncio

# Переменные должны быть заданы до импорта приложения.
os.environ.setdefault("SECRET_KEY", "test-secret-key")
TEST_DB_URL = f"sqlite:///{Path(tempfile.mkdtemp()) / 'blogtron-test.db'}"
os.environ.setdefault("DATABASE_URL", TEST_DB_URL.replace("\\", "/"))

from app.database import create_db_tables, database  # noqa: E402
from app.models import posts  # noqa: E402
from main import app  # noqa: E402


@pytest_asyncio.fixture
async def client():
    """Тестовый клиент API с чистой in-file SQLite базой на каждый тест."""
    create_db_tables()
    await database.connect()
    await database.execute(posts.delete())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://testserver"
    ) as async_client:
        yield async_client
    await database.disconnect()


@pytest_asyncio.fixture
async def auth_headers(client):
    response = await client.post(
        "/token", data={"username": "admin", "password": "securepassword"}
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
