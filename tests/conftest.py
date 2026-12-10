import os
import tempfile
from pathlib import Path

import httpx
import pytest_asyncio

os.environ.setdefault("SECRET_KEY", "test-secret-key")
TEST_DB_URL = f"sqlite:///{Path(tempfile.mkdtemp()) / 'blogtron-test.db'}"
os.environ.setdefault("DATABASE_URL", TEST_DB_URL.replace("\\", "/"))


@pytest_asyncio.fixture
async def client():
    from app.database import create_db_tables, database
    from app.models import posts
    from main import app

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
