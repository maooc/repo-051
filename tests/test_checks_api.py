import pytest
import pytest_asyncio
import re
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.main import app
from app.database import get_db
from app.models import ClosingBatch, CheckResult, AccountingPeriod, PeriodStatus, User


BATCH_NUMBER_PATTERN = re.compile(r"^BATCH-(\d{4})-(\d{3})$")


@pytest.mark.asyncio
async def test_start_precheck_creates_valid_batch_number_format(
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
            response = await client.post(
                f"/api/v1/checks/start/{test_period.id}",
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200, f"Response: {response.text}"
            data = response.json()

            assert "id" in data
            assert "period_id" in data
            assert "batch_number" in data
            assert "started_at" in data
            assert "check_results" in data

            batch_number = data["batch_number"]
            match = BATCH_NUMBER_PATTERN.match(batch_number)
            assert match is not None, f"批次号格式不正确: {batch_number}"

            period_part = match.group(1)
            sequence_part = match.group(2)

            assert period_part == f"{test_period.id:04d}", f"期间部分应为 {test_period.id:04d}，实际为 {period_part}"
            assert sequence_part == "001", f"首次批次号应为 001，实际为 {sequence_part}"

    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_start_precheck_batch_number_increments(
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
            response1 = await client.post(
                f"/api/v1/checks/start/{test_period.id}",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response1.status_code == 200
            data1 = response1.json()
            assert data1["batch_number"] == f"BATCH-{test_period.id:04d}-001"

            await test_session.refresh(test_period)
            assert test_period.status in [PeriodStatus.OPEN, PeriodStatus.READY_TO_CLOSE]

            response2 = await client.post(
                f"/api/v1/checks/start/{test_period.id}",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response2.status_code == 200
            data2 = response2.json()
            assert data2["batch_number"] == f"BATCH-{test_period.id:04d}-002"

            response3 = await client.post(
                f"/api/v1/checks/start/{test_period.id}",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response3.status_code == 200
            data3 = response3.json()
            assert data3["batch_number"] == f"BATCH-{test_period.id:04d}-003"

    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_start_precheck_response_structure(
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
            response = await client.post(
                f"/api/v1/checks/start/{test_period.id}",
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200
            data = response.json()

            required_fields = ["id", "period_id", "batch_number", "started_at", "check_results"]
            for field in required_fields:
                assert field in data, f"返回结构缺少必填字段: {field}"

            assert isinstance(data["id"], int)
            assert isinstance(data["period_id"], int)
            assert isinstance(data["batch_number"], str)
            assert isinstance(data["started_at"], str)
            assert isinstance(data["check_results"], list)

            if data["check_results"]:
                first_result = data["check_results"][0]
                result_fields = [
                    "id", "batch_id", "check_code", "check_name",
                    "provider", "status", "message", "detail",
                    "confirmed_by_id", "confirmed_at", "confirmed_note", "executed_at"
                ]
                for field in result_fields:
                    assert field in first_result, f"CheckResult 缺少字段: {field}"

    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_start_precheck_different_periods_have_independent_sequences(
    test_session: AsyncSession,
    test_user: User,
):
    from app.auth import create_access_token
    from datetime import datetime

    token = create_access_token(
        data={"user_id": test_user.id, "sub": test_user.username, "role": test_user.role.value}
    )

    period1 = AccountingPeriod(
        period_year=2026,
        period_month=1,
        name="2026年1月",
        status=PeriodStatus.OPEN,
        started_at=datetime.utcnow(),
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    test_session.add(period1)

    period2 = AccountingPeriod(
        period_year=2026,
        period_month=2,
        name="2026年2月",
        status=PeriodStatus.OPEN,
        started_at=datetime.utcnow(),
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
            response1 = await client.post(
                f"/api/v1/checks/start/{period1.id}",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response1.status_code == 200
            data1 = response1.json()
            assert data1["batch_number"] == f"BATCH-{period1.id:04d}-001"

            response2 = await client.post(
                f"/api/v1/checks/start/{period2.id}",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response2.status_code == 200
            data2 = response2.json()
            assert data2["batch_number"] == f"BATCH-{period2.id:04d}-001"

            await test_session.refresh(period1)
            response3 = await client.post(
                f"/api/v1/checks/start/{period1.id}",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response3.status_code == 200
            data3 = response3.json()
            assert data3["batch_number"] == f"BATCH-{period1.id:04d}-002"

    finally:
        app.dependency_overrides.clear()
