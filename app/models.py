from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship
from app.database import Base
from datetime import datetime
import enum


class Role(str, enum.Enum):
    ACCOUNTANT = "accountant"
    FINANCE_MANAGER = "finance_manager"
    AUDITOR = "auditor"
    ADMIN = "admin"


class PeriodStatus(str, enum.Enum):
    OPEN = "open"
    CHECKING = "checking"
    READY_TO_CLOSE = "ready_to_close"
    CLOSED = "closed"


class CheckStatus(str, enum.Enum):
    NOT_RUN = "not_run"
    PASSED = "passed"
    FAILED = "failed"
    CONFIRMED = "confirmed"


class AuditAction(str, enum.Enum):
    LOGIN = "login"
    CREATE_PERIOD = "create_period"
    START_PRECHECK = "start_precheck"
    CONFIRM_ANOMALY = "confirm_anomaly"
    EXECUTE_CLOSE = "execute_close"
    SUBMIT_ADJUSTMENT = "submit_adjustment"
    VIEW_REPORT = "view_report"
    CONFIG_CHECK_ITEMS = "config_check_items"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(SQLEnum(Role, name='user_role', values_callable=lambda x: [e.value for e in x]), nullable=False, default=Role.ACCOUNTANT)
    name = Column(String(100), nullable=False)
    email = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AccountingPeriod(Base):
    __tablename__ = "accounting_periods"

    id = Column(Integer, primary_key=True, index=True)
    period_year = Column(Integer, nullable=False)
    period_month = Column(Integer, nullable=False)
    name = Column(String(50), nullable=False)
    status = Column(SQLEnum(PeriodStatus, values_callable=lambda x: [e.value for e in x]), nullable=False, default=PeriodStatus.OPEN)
    started_at = Column(DateTime, default=datetime.utcnow)
    closed_at = Column(DateTime, nullable=True)
    closed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    closing_batches = relationship("ClosingBatch", back_populates="period")
    adjustment_entries = relationship("AdjustmentEntry", back_populates="period")


class ClosingBatch(Base):
    __tablename__ = "closing_batches"

    id = Column(Integer, primary_key=True, index=True)
    period_id = Column(Integer, ForeignKey("accounting_periods.id"), nullable=False)
    batch_number = Column(String(50), unique=True, nullable=False)
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    period = relationship("AccountingPeriod", back_populates="closing_batches")
    check_results = relationship("CheckResult", back_populates="batch")


class CheckResult(Base):
    __tablename__ = "check_results"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey("closing_batches.id"), nullable=False)
    check_code = Column(String(100), nullable=False)
    check_name = Column(String(255), nullable=False)
    provider = Column(String(100), nullable=False)
    status = Column(SQLEnum(CheckStatus, values_callable=lambda x: [e.value for e in x]), nullable=False, default=CheckStatus.NOT_RUN)
    message = Column(Text, nullable=True)
    detail = Column(Text, nullable=True)
    confirmed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    confirmed_at = Column(DateTime, nullable=True)
    confirmed_note = Column(Text, nullable=True)
    executed_at = Column(DateTime, nullable=True)

    batch = relationship("ClosingBatch", back_populates="check_results")


class AdjustmentEntry(Base):
    __tablename__ = "adjustment_entries"

    id = Column(Integer, primary_key=True, index=True)
    period_id = Column(Integer, ForeignKey("accounting_periods.id"), nullable=False)
    entry_number = Column(String(50), unique=True, nullable=False)
    description = Column(Text, nullable=False)
    account_code = Column(String(50), nullable=False)
    account_name = Column(String(255), nullable=False)
    debit_amount = Column(Integer, nullable=False, default=0)
    credit_amount = Column(Integer, nullable=False, default=0)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    period = relationship("AccountingPeriod", back_populates="adjustment_entries")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    action = Column(SQLEnum(AuditAction, values_callable=lambda x: [e.value for e in x]), nullable=False)
    period_id = Column(Integer, ForeignKey("accounting_periods.id"), nullable=True)
    detail = Column(Text, nullable=True)
    ip_address = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
