from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from app.models import Role, PeriodStatus, CheckStatus, AuditAction


class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    user_id: Optional[int] = None
    username: Optional[str] = None
    role: Optional[Role] = None


class UserBase(BaseModel):
    username: str
    name: str
    email: Optional[str] = None


class UserCreate(UserBase):
    password: str
    role: Role = Role.ACCOUNTANT


class UserResponse(UserBase):
    id: int
    role: Role
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class LoginRequest(BaseModel):
    username: str
    password: str


class AccountingPeriodBase(BaseModel):
    period_year: int = Field(ge=2000, le=2100)
    period_month: int = Field(ge=1, le=12)


class AccountingPeriodCreate(AccountingPeriodBase):
    name: Optional[str] = None


class AccountingPeriodResponse(AccountingPeriodBase):
    id: int
    name: str
    status: PeriodStatus
    started_at: datetime
    closed_at: Optional[datetime]
    closed_by_id: Optional[int]
    created_at: datetime

    class Config:
        from_attributes = True


class CheckItemConfig(BaseModel):
    code: str
    name: str
    provider: str
    enabled: bool
    description: str


class CheckItemConfigUpdate(BaseModel):
    enabled: Optional[bool] = None
    description: Optional[str] = None


class CheckResultResponse(BaseModel):
    id: int
    batch_id: int
    check_code: str
    check_name: str
    provider: str
    status: CheckStatus
    message: Optional[str]
    detail: Optional[str]
    confirmed_by_id: Optional[int]
    confirmed_at: Optional[datetime]
    confirmed_note: Optional[str]
    executed_at: Optional[datetime]

    class Config:
        from_attributes = True


class ClosingBatchResponse(BaseModel):
    id: int
    period_id: int
    batch_number: str
    started_at: datetime
    completed_at: Optional[datetime]
    check_results: List[CheckResultResponse] = []

    class Config:
        from_attributes = True


class ConfirmAnomalyRequest(BaseModel):
    check_result_id: int
    note: str


class AdjustmentEntryCreate(BaseModel):
    description: str
    account_code: str
    account_name: str
    debit_amount: int = Field(ge=0)
    credit_amount: int = Field(ge=0)


class AdjustmentEntryResponse(BaseModel):
    id: int
    period_id: int
    entry_number: str
    description: str
    account_code: str
    account_name: str
    debit_amount: int
    credit_amount: int
    created_by_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class ClosingReportItem(BaseModel):
    period: AccountingPeriodResponse
    batches: List[ClosingBatchResponse]
    adjustments: List[AdjustmentEntryResponse]
    summary: dict


class AuditLogResponse(BaseModel):
    id: int
    user_id: int
    action: AuditAction
    period_id: Optional[int]
    detail: Optional[str]
    ip_address: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class MessageResponse(BaseModel):
    message: str
    success: bool = True
