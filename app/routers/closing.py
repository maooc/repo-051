from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime
from app.database import get_db
from app.models import (
    User, AccountingPeriod, PeriodStatus,
    AuditAction, AuditLog
)
from app.schemas import AccountingPeriodResponse
from app.auth import require_finance_manager

router = APIRouter(prefix="/closing", tags=["关账操作"])


@router.post("/execute/{period_id}", response_model=AccountingPeriodResponse)
async def execute_close(
    request: Request,
    period_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_finance_manager)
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
    
    if period.status == PeriodStatus.CLOSED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"期间 {period.name} 已关账"
        )
    
    if period.status != PeriodStatus.READY_TO_CLOSE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"期间状态为 '{period.status.value}'，无法执行关账。"
                   f"需要先完成预检查并确认所有异常（状态应为 'ready_to_close'）"
        )
    
    period.status = PeriodStatus.CLOSED
    period.closed_at = datetime.utcnow()
    period.closed_by_id = current_user.id
    
    audit_log = AuditLog(
        user_id=current_user.id,
        action=AuditAction.EXECUTE_CLOSE,
        period_id=period_id,
        detail=f"执行关账: {period.name}，关账人: {current_user.name}",
        ip_address=request.client.host if request.client else None
    )
    db.add(audit_log)
    
    await db.commit()
    await db.refresh(period)
    
    return period
