import pytest
import pytest_asyncio
import re
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.main import app
from app.database import get_db
from app.models import AdjustmentEntry, AccountingPeriod, PeriodStatus, User


ENTRY_NUMBER_PATTERN = re.compile(r"^ADJ-(\d{4})-(\d{5})$")


@pytest.mark.asyncio
async def test_submit_adjustment_creates_valid_entry_number_format(
    test_session: AsyncSession,
    test_user: User,
    test_period_closed: AccountingPeriod,
):
    from app.auth import create_access_token

    token = create_access_token(
        data={"user_id": test_user.id, "sub": test_user.username, "role": test_user.role.value}
    )

    async def override_get_db():
        yield test_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        async with AsyncClient(app=app, base_url="http://test") as client:
            adjustment_data = {
                "description": "测试调整分录",
                "account_code": "9999",
                "account_name": "以前年度损益调整",
                "debit_amount": 1000,
                "credit_amount": 1000,
            }

            response = await client.post(
                f"/api/v1/adjustments/{test_period_closed.id}",
                json=adjustment_data,
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 201, f"Response: {response.text}"
            data = response.json()

            assert "id" in data
            assert "period_id" in data
            assert "entry_number" in data
            assert "description" in data
            assert "account_code" in data
            assert "account_name" in data
            assert "debit_amount" in data
            assert "credit_amount" in data
            assert "created_by_id" in data
            assert "created_at" in data

            entry_number = data["entry_number"]
            match = ENTRY_NUMBER_PATTERN.match(entry_number)
            assert match is not None, f"分录号格式不正确: {entry_number}"

            period_part = match.group(1)
            sequence_part = match.group(2)

            assert period_part == f"{test_period_closed.id:04d}", f"期间部分应为 {test_period_closed.id:04d}，实际为 {period_part}"
            assert sequence_part == "00001", f"首次分录号应为 00001，实际为 {sequence_part}"

    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_submit_adjustment_entry_number_increments(
    test_session: AsyncSession,
    test_user: User,
    test_period_closed: AccountingPeriod,
):
    from app.auth import create_access_token

    token = create_access_token(
        data={"user_id": test_user.id, "sub": test_user.username, "role": test_user.role.value}
    )

    async def override_get_db():
        yield test_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        async with AsyncClient(app=app, base_url="http://test") as client:
            adjustment_data = {
                "description": "测试调整分录 1",
                "account_code": "9999",
                "account_name": "以前年度损益调整",
                "debit_amount": 1000,
                "credit_amount": 1000,
            }

            response1 = await client.post(
                f"/api/v1/adjustments/{test_period_closed.id}",
                json=adjustment_data,
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response1.status_code == 201
            data1 = response1.json()
            assert data1["entry_number"] == f"ADJ-{test_period_closed.id:04d}-00001"

            adjustment_data2 = {
                "description": "测试调整分录 2",
                "account_code": "9999",
                "account_name": "以前年度损益调整",
                "debit_amount": 2000,
                "credit_amount": 2000,
            }

            response2 = await client.post(
                f"/api/v1/adjustments/{test_period_closed.id}",
                json=adjustment_data2,
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response2.status_code == 201
            data2 = response2.json()
            assert data2["entry_number"] == f"ADJ-{test_period_closed.id:04d}-00002"

            adjustment_data3 = {
                "description": "测试调整分录 3",
                "account_code": "9999",
                "account_name": "以前年度损益调整",
                "debit_amount": 3000,
                "credit_amount": 3000,
            }

            response3 = await client.post(
                f"/api/v1/adjustments/{test_period_closed.id}",
                json=adjustment_data3,
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response3.status_code == 201
            data3 = response3.json()
            assert data3["entry_number"] == f"ADJ-{test_period_closed.id:04d}-00003"

    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_submit_adjustment_response_structure(
    test_session: AsyncSession,
    test_user: User,
    test_period_closed: AccountingPeriod,
):
    from app.auth import create_access_token

    token = create_access_token(
        data={"user_id": test_user.id, "sub": test_user.username, "role": test_user.role.value}
    )

    async def override_get_db():
        yield test_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        async with AsyncClient(app=app, base_url="http://test") as client:
            adjustment_data = {
                "description": "结构测试调整分录",
                "account_code": "1001",
                "account_name": "库存现金",
                "debit_amount": 500,
                "credit_amount": 500,
            }

            response = await client.post(
                f"/api/v1/adjustments/{test_period_closed.id}",
                json=adjustment_data,
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 201
            data = response.json()

            required_fields = [
                "id", "period_id", "entry_number", "description",
                "account_code", "account_name", "debit_amount",
                "credit_amount", "created_by_id", "created_at"
            ]
            for field in required_fields:
                assert field in data, f"返回结构缺少必填字段: {field}"

            assert isinstance(data["id"], int)
            assert isinstance(data["period_id"], int)
            assert isinstance(data["entry_number"], str)
            assert isinstance(data["description"], str)
            assert isinstance(data["account_code"], str)
            assert isinstance(data["account_name"], str)
            assert isinstance(data["debit_amount"], int)
            assert isinstance(data["credit_amount"], int)
            assert isinstance(data["created_by_id"], int)
            assert isinstance(data["created_at"], str)

            assert data["period_id"] == test_period_closed.id
            assert data["description"] == adjustment_data["description"]
            assert data["account_code"] == adjustment_data["account_code"]
            assert data["account_name"] == adjustment_data["account_name"]
            assert data["debit_amount"] == adjustment_data["debit_amount"]
            assert data["credit_amount"] == adjustment_data["credit_amount"]
            assert data["created_by_id"] == test_user.id

    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_submit_adjustment_different_periods_have_independent_sequences(
    test_session: AsyncSession,
    test_user: User,
):
    from app.auth import create_access_token
    from datetime import datetime

    token = create_access_token(
        data={"user_id": test_user.id, "sub": test_user.username, "role": test_user.role.value}
    )

    period1 = AccountingPeriod(
        period_year=2025,
        period_month=11,
        name="2025年11月",
        status=PeriodStatus.CLOSED,
        started_at=datetime.utcnow(),
        closed_at=datetime.utcnow(),
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    test_session.add(period1)

    period2 = AccountingPeriod(
        period_year=2025,
        period_month=10,
        name="2025年10月",
        status=PeriodStatus.CLOSED,
        started_at=datetime.utcnow(),
        closed_at=datetime.utcnow(),
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    test_session.add(period2)
    await test_session.commit()
    await test_session.refresh(period1)
    await test_session.refresh(period2)

    async def override_get_db():
        yield test_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        async with AsyncClient(app=app, base_url="http://test") as client:
            adjustment_data = {
                "description": "期间独立性测试",
                "account_code": "9999",
                "account_name": "以前年度损益调整",
                "debit_amount": 100,
                "credit_amount": 100,
            }

            response1 = await client.post(
                f"/api/v1/adjustments/{period1.id}",
                json=adjustment_data,
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response1.status_code == 201
            data1 = response1.json()
            assert data1["entry_number"] == f"ADJ-{period1.id:04d}-00001"

            response2 = await client.post(
                f"/api/v1/adjustments/{period2.id}",
                json=adjustment_data,
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response2.status_code == 201
            data2 = response2.json()
            assert data2["entry_number"] == f"ADJ-{period2.id:04d}-00001"

            response3 = await client.post(
                f"/api/v1/adjustments/{period1.id}",
                json=adjustment_data,
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response3.status_code == 201
            data3 = response3.json()
            assert data3["entry_number"] == f"ADJ-{period1.id:04d}-00002"

    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_submit_adjustment_requires_closed_period(
    test_session: AsyncSession,
    test_user: User,
    test_period: AccountingPeriod,
):
    from app.auth import create_access_token

    token = create_access_token(
        data={"user_id": test_user.id, "sub": test_user.username, "role": test_user.role.value}
    )

    async def override_get_db():
        yield test_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        async with AsyncClient(app=app, base_url="http://test") as client:
            adjustment_data = {
                "description": "应该失败的调整分录",
                "account_code": "9999",
                "account_name": "以前年度损益调整",
                "debit_amount": 1000,
                "credit_amount": 1000,
            }

            response = await client.post(
                f"/api/v1/adjustments/{test_period.id}",
                json=adjustment_data,
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 400
            data = response.json()
            assert "detail" in data
            assert "关账" in data["detail"]

    finally:
        app.dependency_overrides.clear()
