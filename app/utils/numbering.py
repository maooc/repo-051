from typing import Type
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import DeclarativeMeta


async def count_records_by_period(
    model: Type[DeclarativeMeta],
    period_id: int,
    db: AsyncSession,
    period_column: str = "period_id"
) -> int:
    column = getattr(model, period_column)
    result = await db.execute(
        select(func.count()).where(column == period_id)
    )
    return result.scalar() or 0


async def generate_sequence_number(
    model: Type[DeclarativeMeta],
    period_id: int,
    db: AsyncSession,
    prefix: str,
    sequence_width: int,
    period_column: str = "period_id"
) -> str:
    count = await count_records_by_period(model, period_id, db, period_column)
    next_sequence = count + 1
    return f"{prefix}-{period_id:04d}-{next_sequence:0{sequence_width}d}"
