from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from typing import Optional
from app.database import get_db
from app.models import (
    User, AccountingPeriod, PeriodStatus,
    ClosingBatch, AdjustmentEntry, CheckStatus,
    AuditAction, AuditLog
)
from app.schemas import ClosingReportItem, MessageResponse
from app.auth import get_current_user, require_auditor_read

router = APIRouter(prefix="/reports", tags=["关账报告"])


@router.get("/{period_id}", response_model=ClosingReportItem)
async def get_closing_report(
    request: Request,
    period_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_auditor_read)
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
    
    result = await db.execute(
        select(ClosingBatch)
        .options(selectinload(ClosingBatch.check_results))
        .where(ClosingBatch.period_id == period_id)
        .order_by(ClosingBatch.created_at.desc())
    )
    batches = result.scalars().all()
    
    result = await db.execute(
        select(AdjustmentEntry)
        .where(AdjustmentEntry.period_id == period_id)
        .order_by(AdjustmentEntry.created_at.desc())
    )
    adjustments = result.scalars().all()
    
    total_checks = 0
    passed_checks = 0
    failed_checks = 0
    confirmed_checks = 0
    total_adjustments_amount = 0
    
    for batch in batches:
        for check_result in batch.check_results:
            total_checks += 1
            if check_result.status == CheckStatus.PASSED:
                passed_checks += 1
            elif check_result.status == CheckStatus.FAILED:
                failed_checks += 1
            elif check_result.status == CheckStatus.CONFIRMED:
                confirmed_checks += 1
    
    for adj in adjustments:
        total_adjustments_amount += adj.debit_amount
    
    summary = {
        "period": {
            "id": period.id,
            "name": period.name,
            "year": period.period_year,
            "month": period.period_month,
            "status": period.status.value,
            "started_at": period.started_at.isoformat() if period.started_at else None,
            "closed_at": period.closed_at.isoformat() if period.closed_at else None,
            "closed_by_id": period.closed_by_id
        },
        "batches": {
            "total": len(batches),
            "latest_batch_number": batches[0].batch_number if batches else None
        },
        "checks": {
            "total": total_checks,
            "passed": passed_checks,
            "failed": failed_checks,
            "confirmed": confirmed_checks
        },
        "adjustments": {
            "total_count": len(adjustments),
            "total_amount": total_adjustments_amount
        }
    }
    
    audit_log = AuditLog(
        user_id=current_user.id,
        action=AuditAction.VIEW_REPORT,
        period_id=period_id,
        detail=f"查看关账报告: {period.name}",
        ip_address=request.client.host if request.client else None
    )
    db.add(audit_log)
    await db.commit()
    
    return ClosingReportItem(
        period=period,
        batches=list(batches),
        adjustments=list(adjustments),
        summary=summary
    )
