from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Dict, Any
from app.database import get_db
from app.models import User, AuditAction, AuditLog
from app.schemas import CheckItemConfig, CheckItemConfigUpdate
from app.auth import require_accountant, get_current_user
from app.mock_providers import get_all_check_items

router = APIRouter(prefix="/check-items", tags=["检查项配置"])

_check_items_config: Dict[str, Dict[str, Any]] = {}


def _init_check_items():
    global _check_items_config
    if not _check_items_config:
        for item in get_all_check_items():
            _check_items_config[item["code"]] = {
                **item,
                "enabled": item.get("enabled", True)
            }


_init_check_items()


@router.get("/", response_model=List[CheckItemConfig])
async def list_check_items(
    current_user: User = Depends(get_current_user)
):
    items = []
    for code, config in _check_items_config.items():
        items.append(CheckItemConfig(
            code=code,
            name=config["name"],
            provider=config["provider"],
            enabled=config.get("enabled", True),
            description=config.get("description", "")
        ))
    return items


@router.patch("/{code}", response_model=CheckItemConfig)
async def update_check_item(
    request: Request,
    code: str,
    update_data: CheckItemConfigUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_accountant)
):
    if code not in _check_items_config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"检查项 {code} 不存在"
        )
    
    changes = []
    if update_data.enabled is not None:
        old_enabled = _check_items_config[code].get("enabled", True)
        if old_enabled != update_data.enabled:
            changes.append(f"enabled: {old_enabled} -> {update_data.enabled}")
        _check_items_config[code]["enabled"] = update_data.enabled
    
    if update_data.description is not None:
        old_desc = _check_items_config[code].get("description", "")
        if old_desc != update_data.description:
            changes.append(f"description updated")
        _check_items_config[code]["description"] = update_data.description
    
    if changes:
        audit_log = AuditLog(
            user_id=current_user.id,
            action=AuditAction.CONFIG_CHECK_ITEMS,
            detail=f"更新检查项配置 {code}: {', '.join(changes)}",
            ip_address=request.client.host if request.client else None
        )
        db.add(audit_log)
        await db.commit()
    
    config = _check_items_config[code]
    return CheckItemConfig(
        code=code,
        name=config["name"],
        provider=config["provider"],
        enabled=config.get("enabled", True),
        description=config.get("description", "")
    )


def get_enabled_check_codes() -> List[str]:
    return [
        code for code, config in _check_items_config.items()
        if config.get("enabled", True)
    ]
