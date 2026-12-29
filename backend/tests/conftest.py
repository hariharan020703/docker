import asyncio
import os
import socket

import asyncpg
import httpx
import pytest
import pytest_asyncio
import uvicorn
from sqlalchemy.engine import make_url

TEST_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://queuelive:queuelive@localhost:5432/queuelive_test"
)
if not make_url(TEST_URL).database.endswith("_test"):
    raise RuntimeError("TEST_DATABASE_URL must point at a database whose name ends in _test")

os.environ["DATABASE_URL"] = TEST_URL
os.environ["STAFF_PASSWORD"] = "test-password"
os.environ["JWT_SECRET"] = "test-secret-that-is-at-least-32-characters"

from sqlalchemy import text

from app.db import SessionLocal, engine
from app.main import app
from app.seed import init_db


@pytest_asyncio.fixture(scope="session", autouse=True)
async def database():
    url = make_url(TEST_URL)
    admin = await asyncpg.connect(
        user=url.username, password=url.password, host=url.host, port=url.port, database="postgres"
    )
    try:
        if not await admin.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", url.database):
            await admin.execute(f'CREATE DATABASE "{url.database}"')
    finally:
        await admin.close()
    await init_db(engine)


@pytest_asyncio.fixture(autouse=True)
async def clean_tokens(database):
    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE tokens RESTART IDENTITY"))


@pytest_asyncio.fixture(scope="session")
async def base_url(database):
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    task = asyncio.create_task(server.serve(sockets=[sock]))
    while not server.started:
        if task.done():
            task.result()
        await asyncio.sleep(0.02)
    yield f"127.0.0.1:{sock.getsockname()[1]}"
    server.should_exit = True
    await task


@pytest_asyncio.fixture
async def client(base_url):
    async with httpx.AsyncClient(base_url=f"http://{base_url}", timeout=30) as c:
        yield c


@pytest_asyncio.fixture
async def staff(client):
    response = await client.post("/api/staff/login", json={"password": "test-password"})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def session_factory():
    return SessionLocal
