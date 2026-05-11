from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime
from app.database import get_db
from app.models import (
    User, AccountingPeriod, PeriodStatus,
    AdjustmentEntry, AuditAction, AuditLog
)
from app.schemas import (
    AdjustmentEntryCreate, AdjustmentEntryResponse
)
from app.auth import require_accountant
from app.utils.numbering import generate_sequence_number

router = APIRouter(prefix="/adjustments", tags=["调整分录"])


async def _generate_entry_number(period_id: int, db: AsyncSession) -> str:
    return await generate_sequence_number(
        model=AdjustmentEntry,
        period_id=period_id,
        db=db,
        prefix="ADJ",
        sequence_width=5
    )


@router.post("/{period_id}", response_model=AdjustmentEntryResponse, status_code=status.HTTP_201_CREATED)
async def submit_adjustment(
    request: Request,
    period_id: int,
    entry_data: AdjustmentEntryCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_accountant)
):
    result = await db.execute(
        select(AccountingPeriod).where(AccountingPeriod.id == period_id)
    )
    period = result.scalar_one_or_none()
    
    if not period:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="会计期间不存在"
        )
    
    if period.status != PeriodStatus.CLOSED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"调整分录只能在关账后提交。"
                   f"当前期间状态: {period.status.value}"
        )
    
    if entry_data.debit_amount != entry_data.credit_amount:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"调整分录借贷方金额必须相等。"
                   f"借方: {entry_data.debit_amount}, 贷方: {entry_data.credit_amount}"
        )
    
    if entry_data.debit_amount == 0 and entry_data.credit_amount == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="调整分录金额不能为零"
        )
    
    entry_number = await _generate_entry_number(period_id, db)
    
    entry = AdjustmentEntry(
        period_id=period_id,
        entry_number=entry_number,
        description=entry_data.description,
        account_code=entry_data.account_code,
        account_name=entry_data.account_name,
        debit_amount=entry_data.debit_amount,
        credit_amount=entry_data.credit_amount,
        created_by_id=current_user.id
    )
    db.add(entry)
    
    audit_log = AuditLog(
        user_id=current_user.id,
        action=AuditAction.SUBMIT_ADJUSTMENT,
        period_id=period_id,
        detail=f"提交调整分录: {entry_number}，科目: {entry_data.account_code} {entry_data.account_name}，金额: {entry_data.debit_amount}",
        ip_address=request.client.host if request.client else None
    )
    db.add(audit_log)
    
    await db.commit()
    await db.refresh(entry)
    
    return entry
