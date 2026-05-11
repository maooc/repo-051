from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import timedelta
from app.database import get_db
from app.models import User, AuditAction, AuditLog
from app.schemas import LoginRequest, Token, MessageResponse
from app.auth import verify_password, create_access_token, get_password_hash
from app.config import settings

router = APIRouter(prefix="/auth", tags=["认证"])


@router.post("/login", response_model=Token)
async def login(
    request: Request,
    login_data: LoginRequest,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(User).where(User.username == login_data.username))
    user = result.scalar_one_or_none()
    
    if not user or not verify_password(login_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户已被停用"
        )
    
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={
            "sub": user.username,
            "user_id": user.id,
            "role": user.role.value
        },
        expires_delta=access_token_expires
    )
    
    audit_log = AuditLog(
        user_id=user.id,
        action=AuditAction.LOGIN,
        detail=f"用户登录成功，角色: {user.role.value}",
        ip_address=request.client.host if request.client else None
    )
    db.add(audit_log)
    await db.commit()
    
    return Token(access_token=access_token, token_type="bearer")


@router.post("/test-create-user", response_model=MessageResponse, include_in_schema=False)
async def create_test_user(db: AsyncSession = Depends(get_db)):
    test_users = [
        {
            "username": "accountant",
            "password": "accountant123",
            "name": "张会计",
            "role": "accountant"
        },
        {
            "username": "manager",
            "password": "manager123",
            "name": "李经理",
            "role": "finance_manager"
        },
        {
            "username": "auditor",
            "password": "auditor123",
            "name": "王审计",
            "role": "auditor"
        },
        {
            "username": "admin",
            "password": "admin123",
            "name": "赵管理员",
            "role": "admin"
        }
    ]
    
    created = 0
    for user_data in test_users:
        result = await db.execute(select(User).where(User.username == user_data["username"]))
        existing = result.scalar_one_or_none()
        if not existing:
            user = User(
                username=user_data["username"],
                password_hash=get_password_hash(user_data["password"]),
                name=user_data["name"],
                role=user_data["role"]
            )
            db.add(user)
            created += 1
    
    await db.commit()
    return MessageResponse(message=f"已创建 {created} 个测试用户")
