import os
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from main import app
from src import dependencies
from config import settings


test_async_engine = create_async_engine(
    url=settings.get_async_db_url(),
    echo=True,
    pool_pre_ping=True,
)

test_async_session_maker = async_sessionmaker(
    test_async_engine,
    expire_on_commit=False
)


@pytest.fixture(autouse=True, scope='session')
def set_testing_env():
    os.environ['TESTING'] = 'True'
    yield
    os.environ.pop('TESTING', None)


@pytest_asyncio.fixture
async def db_session():
    async with test_async_session_maker() as session:
        yield session


@pytest.fixture
def override_db_dependency(db_session):
    async def override():
        yield db_session

    app.dependency_overrides[dependencies.create_database_session] = override
    yield
    app.dependency_overrides.pop(dependencies.create_database_session, None)


@pytest.fixture
def mock_redis():
    mock = AsyncMock(spec=Redis)
    mock.get = AsyncMock(return_value=None)
    mock.set = AsyncMock(return_value=True)
    mock.exists = AsyncMock(return_value=False)
    mock.delete = AsyncMock(return_value=False)
    mock.ttl = AsyncMock(return_value=-1)
    mock.expire = AsyncMock(return_value=True)
    return mock


@pytest.fixture
def override_redis_dependencies(mock_redis):
    overrides = [
        dependencies.get_redis_cache_client,
        dependencies.get_redis_broker_client,
        dependencies.get_redis_session_client,
        dependencies.get_redis_verification_codes_client,
    ]
    for dep in overrides:
        app.dependency_overrides[dep] = mock_redis
    yield mock_redis
    for dep in overrides:
        app.dependency_overrides.pop(dep, None)


@pytest.fixture
def client(
    override_redis_dependencies,
    override_db_dependency,
):
    with TestClient(app) as client:
        yield client