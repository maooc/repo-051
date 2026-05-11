import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import select
from app.database import Base
from app.models import User, Role, AccountingPeriod, PeriodStatus
from app.auth import get_password_hash
from app.config import settings


async def init_database():
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    async_session = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    
    async with async_session() as session:
        users = [
            {
                "username": "accountant",
                "password": "accountant123",
                "name": "张会计",
                "role": Role.ACCOUNTANT,
                "email": "accountant@example.com"
            },
            {
                "username": "manager",
                "password": "manager123",
                "name": "李经理",
                "role": Role.FINANCE_MANAGER,
                "email": "manager@example.com"
            },
            {
                "username": "auditor",
                "password": "auditor123",
                "name": "王审计",
                "role": Role.AUDITOR,
                "email": "auditor@example.com"
            },
            {
                "username": "admin",
                "password": "admin123",
                "name": "赵管理员",
                "role": Role.ADMIN,
                "email": "admin@example.com"
            }
        ]
        
        for user_data in users:
            result = await session.execute(
                select(User).where(User.username == user_data["username"])
            )
            existing = result.scalar_one_or_none()
            
            if not existing:
                user = User(
                    username=user_data["username"],
                    password_hash=get_password_hash(user_data["password"]),
                    name=user_data["name"],
                    role=user_data["role"],
                    email=user_data["email"]
                )
                session.add(user)
                print(f"创建用户: {user_data['username']} (密码: {user_data['password']})")
        
        periods = [
            {
                "year": 2026,
                "month": 4,
                "name": "2026年4月",
                "status": PeriodStatus.OPEN
            }
        ]
        
        for period_data in periods:
            result = await session.execute(
                select(AccountingPeriod).where(
                    AccountingPeriod.period_year == period_data["year"],
                    AccountingPeriod.period_month == period_data["month"]
                )
            )
            existing = result.scalar_one_or_none()
            
            if not existing:
                period = AccountingPeriod(
                    period_year=period_data["year"],
                    period_month=period_data["month"],
                    name=period_data["name"],
                    status=period_data["status"]
                )
                session.add(period)
                print(f"创建会计期间: {period_data['name']}")
        
        await session.commit()
    
    await engine.dispose()
    print("\n数据库初始化完成！")
    print("\n测试账号信息:")
    print("  - accountant (会计): 账号=accountant, 密码=accountant123")
    print("  - manager (财务经理): 账号=manager, 密码=manager123")
    print("  - auditor (审计): 账号=auditor, 密码=auditor123")
    print("  - admin (管理员): 账号=admin, 密码=admin123")


if __name__ == "__main__":
    asyncio.run(init_database())
