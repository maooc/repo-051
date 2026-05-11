from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from app.database import get_db
from app.models import (
    User, AccountingPeriod, PeriodStatus, 
    AuditAction, AuditLog
)
from app.schemas import (
    AccountingPeriodCreate, AccountingPeriodResponse
)
from app.auth import require_accountant

router = APIRouter(prefix="/periods", tags=["会计期间"])


@router.post("/", response_model=AccountingPeriodResponse, status_code=status.HTTP_201_CREATED)
async def create_period(
    request: Request,
    period_data: AccountingPeriodCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_accountant)
):
    existing_result = await db.execute(
        select(AccountingPeriod).where(
            and_(
                AccountingPeriod.period_year == period_data.period_year,
                AccountingPeriod.period_month == period_data.period_month
            )
        )
    )
    existing = existing_result.scalar_one_or_none()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"会计期间 {period_data.period_year}年{period_data.period_month}月 已存在"
        )
    
    name = period_data.name or f"{period_data.period_year}年{period_data.period_month}月"
    
    period = AccountingPeriod(
        period_year=period_data.period_year,
        period_month=period_data.period_month,
        name=name,
        status=PeriodStatus.OPEN
    )
    db.add(period)
    
    audit_log = AuditLog(
        user_id=current_user.id,
        action=AuditAction.CREATE_PERIOD,
        period_id=None,
        detail=f"创建会计期间: {name}",
        ip_address=request.client.host if request.client else None
    )
    db.add(audit_log)
    
    await db.commit()
    await db.refresh(period)
    
    return period
