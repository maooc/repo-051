import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import ClosingBatch, AdjustmentEntry
from app.utils.numbering import count_records_by_period, generate_sequence_number


class TestCountRecordsByPeriod:
    @pytest.mark.asyncio
    async def test_count_empty_table(self, test_session: AsyncSession):
        count = await count_records_by_period(ClosingBatch, 1, test_session)
        assert count == 0

    @pytest.mark.asyncio
    async def test_count_single_record(self, test_session: AsyncSession):
        batch = ClosingBatch(period_id=1, batch_number="BATCH-0001-001")
        test_session.add(batch)
        await test_session.commit()

        count = await count_records_by_period(ClosingBatch, 1, test_session)
        assert count == 1

    @pytest.mark.asyncio
    async def test_count_multiple_records_same_period(self, test_session: AsyncSession):
        for i in range(5):
            batch = ClosingBatch(period_id=1, batch_number=f"BATCH-0001-00{i+1}")
            test_session.add(batch)
        await test_session.commit()

        count = await count_records_by_period(ClosingBatch, 1, test_session)
        assert count == 5

    @pytest.mark.asyncio
    async def test_count_different_periods(self, test_session: AsyncSession):
        from collections import defaultdict
        period_counters = defaultdict(int)
        for period_id in [1, 1, 2, 2, 2]:
            period_counters[period_id] += 1
            batch = ClosingBatch(
                period_id=period_id,
                batch_number=f"BATCH-{period_id:04d}-{period_counters[period_id]:03d}"
            )
            test_session.add(batch)
        await test_session.commit()

        count_period_1 = await count_records_by_period(ClosingBatch, 1, test_session)
        count_period_2 = await count_records_by_period(ClosingBatch, 2, test_session)
        count_period_3 = await count_records_by_period(ClosingBatch, 3, test_session)

        assert count_period_1 == 2
        assert count_period_2 == 3
        assert count_period_3 == 0


class TestGenerateSequenceNumber:
    @pytest.mark.asyncio
    async def test_generate_batch_number_first(self, test_session: AsyncSession):
        number = await generate_sequence_number(
            model=ClosingBatch,
            period_id=1,
            db=test_session,
            prefix="BATCH",
            sequence_width=3
        )
        assert number == "BATCH-0001-001"

    @pytest.mark.asyncio
    async def test_generate_batch_number_subsequent(self, test_session: AsyncSession):
        for i in range(3):
            batch = ClosingBatch(period_id=5, batch_number=f"BATCH-0005-00{i+1}")
            test_session.add(batch)
        await test_session.commit()

        number = await generate_sequence_number(
            model=ClosingBatch,
            period_id=5,
            db=test_session,
            prefix="BATCH",
            sequence_width=3
        )
        assert number == "BATCH-0005-004"

    @pytest.mark.asyncio
    async def test_generate_entry_number_first(self, test_session: AsyncSession):
        number = await generate_sequence_number(
            model=AdjustmentEntry,
            period_id=1,
            db=test_session,
            prefix="ADJ",
            sequence_width=5
        )
        assert number == "ADJ-0001-00001"

    @pytest.mark.asyncio
    async def test_generate_entry_number_subsequent(self, test_session: AsyncSession):
        for i in range(10):
            entry = AdjustmentEntry(
                period_id=3,
                entry_number=f"ADJ-0003-{i+1:05d}",
                description="test",
                account_code="1001",
                account_name="现金",
                debit_amount=100,
                credit_amount=100,
                created_by_id=1
            )
            test_session.add(entry)
        await test_session.commit()

        number = await generate_sequence_number(
            model=AdjustmentEntry,
            period_id=3,
            db=test_session,
            prefix="ADJ",
            sequence_width=5
        )
        assert number == "ADJ-0003-00011"

    @pytest.mark.asyncio
    async def test_batch_number_format_compatibility(self, test_session: AsyncSession):
        number1 = await generate_sequence_number(
            model=ClosingBatch,
            period_id=1,
            db=test_session,
            prefix="BATCH",
            sequence_width=3
        )
        assert number1.startswith("BATCH-")
        parts = number1.split("-")
        assert len(parts) == 3
        assert parts[0] == "BATCH"
        assert len(parts[1]) == 4
        assert len(parts[2]) == 3

        batch = ClosingBatch(period_id=1, batch_number=number1)
        test_session.add(batch)
        await test_session.commit()

        number2 = await generate_sequence_number(
            model=ClosingBatch,
            period_id=1,
            db=test_session,
            prefix="BATCH",
            sequence_width=3
        )
        assert number2 == "BATCH-0001-002"

    @pytest.mark.asyncio
    async def test_entry_number_format_compatibility(self, test_session: AsyncSession):
        number1 = await generate_sequence_number(
            model=AdjustmentEntry,
            period_id=1,
            db=test_session,
            prefix="ADJ",
            sequence_width=5
        )
        assert number1.startswith("ADJ-")
        parts = number1.split("-")
        assert len(parts) == 3
        assert parts[0] == "ADJ"
        assert len(parts[1]) == 4
        assert len(parts[2]) == 5

        entry = AdjustmentEntry(
            period_id=1,
            entry_number=number1,
            description="test",
            account_code="1001",
            account_name="现金",
            debit_amount=100,
            credit_amount=100,
            created_by_id=1
        )
        test_session.add(entry)
        await test_session.commit()

        number2 = await generate_sequence_number(
            model=AdjustmentEntry,
            period_id=1,
            db=test_session,
            prefix="ADJ",
            sequence_width=5
        )
        assert number2 == "ADJ-0001-00002"

    @pytest.mark.asyncio
    async def test_large_sequence_number(self, test_session: AsyncSession):
        for i in range(999):
            batch = ClosingBatch(period_id=10, batch_number=f"BATCH-0010-{i+1:03d}")
            test_session.add(batch)
        await test_session.commit()

        number = await generate_sequence_number(
            model=ClosingBatch,
            period_id=10,
            db=test_session,
            prefix="BATCH",
            sequence_width=3
        )
        assert number == "BATCH-0010-1000"
