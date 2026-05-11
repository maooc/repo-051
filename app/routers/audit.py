from fastapi import APIRouter, Depends, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from typing import List, Optional
from datetime import datetime
from app.database import get_db
from app.models import (
    AuditLog, AuditAction
)
from app.schemas import AuditLogResponse
from app.auth import require_auditor_read

router = APIRouter(prefix="/audit-logs", tags=["审计日志"])


@router.get("/", response_model=List[AuditLogResponse])
async def list_audit_logs(
    user_id: Optional[int] = None,
    action: Optional[AuditAction] = None,
    period_id: Optional[int] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: AuditLog = Depends(require_auditor_read)
):
    query = select(AuditLog).order_by(desc(AuditLog.created_at))
    
    if user_id is not None:
        query = query.where(AuditLog.user_id == user_id)
    
    if action is not None:
        query = query.where(AuditLog.action == action)
    
    if period_id is not None:
        query = query.where(AuditLog.period_id == period_id)
    
    if start_date is not None:
        query = query.where(AuditLog.created_at >= start_date)
    
    if end_date is not None:
        query = query.where(AuditLog.created_at <= end_date)
    
    query = query.offset(skip).limit(limit)
    
    result = await db.execute(query)
    logs = result.scalars().all()
    return logs
