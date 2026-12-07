import os
import uuid
from unittest.mock import AsyncMock, MagicMock
import pytest
from sqlalchemy.ext.asyncio import AsyncSession


os.environ.setdefault("ORDER_DATABASE_URL", "postgresql+asyncpg://postgres:postgres@user-db:5432/user_db")
os.environ.setdefault("USER_DATABASE_URL", "postgresql+asyncpg://postgres:postgres@catalog-db:5432/catalog_db")
os.environ.setdefault("CATALOG_DATABASE_URL", "postgresql+asyncpg://postgres:postgres@order-db:5432/order_db")
os.environ.setdefault("CATALOG_SERVICE_URL", "http://localhost:8002")
os.environ.setdefault("JWT_SECRET", "test_secret_key")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
os.environ.setdefault("REFRESH_TOKEN_EXPIRE_DAYS", "7")

@pytest.fixture()
def mock_db() -> AsyncMock:
    session = AsyncMock(spec=AsyncSession)
    session.add = MagicMock()
    session.commit = AsyncMock()
    session.refresh = AsyncMock()
    session.execute = AsyncMock()
    return session

@pytest.fixture()
def user_id() -> uuid.UUID:
    return uuid.uuid4()

@pytest.fixture()
def product_id() -> uuid.UUID:
    return uuid.uuid4()
