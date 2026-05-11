import pytest
import pytest_asyncio
from datetime import datetime
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient
from app.database import Base, get_db
from app.models import User, Role, AccountingPeriod, PeriodStatus
from app.auth import get_password_hash, create_access_token
from app.main import app


@pytest_asyncio.fixture
async def test_engine():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def test_session(test_engine):
    TestingSessionLocal = async_sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    async with TestingSessionLocal() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def test_user(test_session: AsyncSession):
    user = User(
        username="test_accountant",
        name="Test Accountant",
        password_hash=get_password_hash("test_password"),
        role=Role.ACCOUNTANT,
        email="test@example.com",
        is_active=True,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user


@pytest_asyncio.fixture
def test_user_token(test_user: User):
    token = create_access_token(
        data={"user_id": test_user.id, "sub": test_user.username, "role": test_user.role.value}
    )
    return token


@pytest_asyncio.fixture
async def test_period(test_session: AsyncSession):
    period = AccountingPeriod(
        period_year=2026,
        period_month=1,
        name="2026年1月",
        status=PeriodStatus.OPEN,
        started_at=datetime.utcnow(),
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    test_session.add(period)
    await test_session.commit()
    await test_session.refresh(period)
    return period


@pytest_asyncio.fixture
async def test_period_closed(test_session: AsyncSession):
    period = AccountingPeriod(
        period_year=2025,
        period_month=12,
        name="2025年12月",
        status=PeriodStatus.CLOSED,
        started_at=datetime.utcnow(),
        closed_at=datetime.utcnow(),
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    test_session.add(period)
    await test_session.commit()
    await test_session.refresh(period)
    return period


@pytest_asyncio.fixture
async def client_override(test_session: AsyncSession, test_user: User):
    async def override_get_db():
        yield test_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()


@pytest.fixture
def auth_headers(test_user_token: str):
    return {"Authorization": f"Bearer {test_user_token}"}
