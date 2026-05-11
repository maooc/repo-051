from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from sqlalchemy.orm import selectinload
from typing import List
from datetime import datetime
from app.database import get_db
from app.models import (
    User, AccountingPeriod, PeriodStatus,
    ClosingBatch, CheckResult, CheckStatus,
    AuditAction, AuditLog
)
from app.schemas import (
    ClosingBatchResponse, CheckResultResponse,
    ConfirmAnomalyRequest
)
from app.auth import require_accountant, get_current_user
from app.mock_providers import run_check_item, get_check_item_by_code
from app.routers.check_items import get_enabled_check_codes
from app.utils.numbering import generate_sequence_number

router = APIRouter(prefix="/checks", tags=["预检查"])


async def _generate_batch_number(period_id: int, db: AsyncSession) -> str:
    return await generate_sequence_number(
        model=ClosingBatch,
        period_id=period_id,
        db=db,
        prefix="BATCH",
        sequence_width=3
    )


def _check_period_operation(
    period: AccountingPeriod,
    allowed_statuses: List[PeriodStatus],
    operation: str
):
    if period.status == PeriodStatus.CLOSED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"期间 {period.name} 已关账，无法{operation}"
        )
    if period.status not in allowed_statuses:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"期间状态为 '{period.status.value}'，无法{operation}。"
                   f"允许状态: {[s.value for s in allowed_statuses]}"
        )


@router.post("/start/{period_id}", response_model=ClosingBatchResponse)
async def start_precheck(
    request: Request,
    period_id: int,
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
    
    _check_period_operation(
        period,
        [PeriodStatus.OPEN, PeriodStatus.READY_TO_CLOSE],
        "发起预检查"
    )
    
    period.status = PeriodStatus.CHECKING
    
    batch_number = await _generate_batch_number(period_id, db)
    batch = ClosingBatch(
        period_id=period_id,
        batch_number=batch_number
    )
    db.add(batch)
    await db.flush()
    
    check_codes = get_enabled_check_codes()
    
    for code in check_codes:
        check_item_info = get_check_item_by_code(code)
        if not check_item_info:
            continue
        
        provider_result = await run_check_item(code, period.period_year, period.period_month)
        
        check_status = CheckStatus.PASSED if provider_result.passed else CheckStatus.FAILED
        
        check_result = CheckResult(
            batch_id=batch.id,
            check_code=code,
            check_name=check_item_info["name"],
            provider=check_item_info["provider"],
            status=check_status,
            message=provider_result.message,
            detail=provider_result.detail,
            executed_at=datetime.utcnow()
        )
        db.add(check_result)
    
    batch.completed_at = datetime.utcnow()
    
    result = await db.execute(
        select(CheckResult).where(
            and_(
                CheckResult.batch_id == batch.id,
                CheckResult.status == CheckStatus.FAILED
            )
        )
    )
    failed_count = len(result.scalars().all())
    
    if failed_count == 0:
        period.status = PeriodStatus.READY_TO_CLOSE
    else:
        period.status = PeriodStatus.OPEN
    
    audit_log = AuditLog(
        user_id=current_user.id,
        action=AuditAction.START_PRECHECK,
        period_id=period_id,
        detail=f"发起预检查，批次号: {batch_number}，失败检查项: {failed_count}",
        ip_address=request.client.host if request.client else None
    )
    db.add(audit_log)
    
    await db.commit()
    await db.refresh(batch)
    
    result = await db.execute(
        select(ClosingBatch)
        .options(selectinload(ClosingBatch.check_results))
        .where(ClosingBatch.id == batch.id)
    )
    batch_with_results = result.scalar_one_or_none()
    
    return batch_with_results


@router.get("/results/{batch_id}", response_model=ClosingBatchResponse)
async def get_check_results(
    batch_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(ClosingBatch)
        .options(selectinload(ClosingBatch.check_results))
        .where(ClosingBatch.id == batch_id)
    )
    batch = result.scalar_one_or_none()
    
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="检查批次不存在"
        )
    
    return batch


@router.post("/confirm-anomaly", response_model=CheckResultResponse)
async def confirm_anomaly(
    request: Request,
    confirm_data: ConfirmAnomalyRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_accountant)
):
    result = await db.execute(
        select(CheckResult).where(CheckResult.id == confirm_data.check_result_id)
    )
    check_result = result.scalar_one_or_none()
    
    if not check_result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="检查结果不存在"
        )
    
    if check_result.status != CheckStatus.FAILED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"只能确认状态为 'failed' 的检查项，当前状态: {check_result.status.value}"
        )
    
    result = await db.execute(
        select(ClosingBatch).where(ClosingBatch.id == check_result.batch_id)
    )
    batch = result.scalar_one_or_none()
    
    result = await db.execute(
        select(AccountingPeriod).where(AccountingPeriod.id == batch.period_id)
    )
    period = result.scalar_one_or_none()
    
    _check_period_operation(
        period,
        [PeriodStatus.OPEN, PeriodStatus.CHECKING, PeriodStatus.READY_TO_CLOSE],
        "确认异常"
    )
    
    check_result.status = CheckStatus.CONFIRMED
    check_result.confirmed_by_id = current_user.id
    check_result.confirmed_at = datetime.utcnow()
    check_result.confirmed_note = confirm_data.note
    
    result = await db.execute(
        select(CheckResult).where(
            and_(
                CheckResult.batch_id == batch.id,
                CheckResult.status == CheckStatus.FAILED
            )
        )
    )
    remaining_failed = len(result.scalars().all())
    
    if remaining_failed == 0:
        period.status = PeriodStatus.READY_TO_CLOSE
    
    audit_log = AuditLog(
        user_id=current_user.id,
        action=AuditAction.CONFIRM_ANOMALY,
        period_id=period.id,
        detail=f"确认异常: 检查项 {check_result.check_code} ({check_result.check_name})，备注: {confirm_data.note}",
        ip_address=request.client.host if request.client else None
    )
    db.add(audit_log)
    
    await db.commit()
    await db.refresh(check_result)
    
    return check_result
