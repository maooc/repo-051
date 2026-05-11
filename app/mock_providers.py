from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional
import json
import random


@dataclass
class CheckResult:
    passed: bool
    message: str
    detail: Optional[str] = None


class BaseCheckProvider(ABC):
    @property
    @abstractmethod
    def provider_name(self) -> str:
        pass

    @property
    @abstractmethod
    def check_items(self) -> List[dict]:
        pass

    @abstractmethod
    async def execute_check(self, check_code: str, period_year: int, period_month: int) -> CheckResult:
        pass


class MockExpenseProvider(BaseCheckProvider):
    @property
    def provider_name(self) -> str:
        return "expense_system"

    @property
    def check_items(self) -> List[dict]:
        return [
            {
                "code": "EXP-001",
                "name": "未审批报销单检查",
                "description": "检查是否存在未审批的报销单据",
                "enabled": True
            },
            {
                "code": "EXP-002",
                "name": "未过账报销单检查",
                "description": "检查是否存在已审批但未过账的报销单据",
                "enabled": True
            }
        ]

    async def execute_check(self, check_code: str, period_year: int, period_month: int) -> CheckResult:
        if check_code == "EXP-001":
            pending_count = random.randint(0, 3)
            if pending_count == 0:
                return CheckResult(
                    passed=True,
                    message="未审批报销单检查通过",
                    detail=json.dumps({"pending_count": 0, "items": []}, ensure_ascii=False)
                )
            else:
                items = [
                    {"id": f"EXP-{i+1:05d}", "amount": random.randint(100, 10000), "applicant": f"员工{i+1}"}
                    for i in range(pending_count)
                ]
                return CheckResult(
                    passed=False,
                    message=f"存在 {pending_count} 份未审批报销单",
                    detail=json.dumps({"pending_count": pending_count, "items": items}, ensure_ascii=False)
                )
        elif check_code == "EXP-002":
            unposted_count = random.randint(0, 2)
            if unposted_count == 0:
                return CheckResult(
                    passed=True,
                    message="未过账报销单检查通过",
                    detail=json.dumps({"unposted_count": 0, "items": []}, ensure_ascii=False)
                )
            else:
                items = [
                    {"id": f"EXP-P{i+1:05d}", "amount": random.randint(500, 20000), "date": f"2024-0{random.randint(1,9)}-{random.randint(1,28)}"}
                    for i in range(unposted_count)
                ]
                return CheckResult(
                    passed=False,
                    message=f"存在 {unposted_count} 份未过账报销单",
                    detail=json.dumps({"unposted_count": unposted_count, "items": items}, ensure_ascii=False)
                )
        return CheckResult(passed=True, message="检查项不存在", detail=None)


class MockBankProvider(BaseCheckProvider):
    @property
    def provider_name(self) -> str:
        return "bank_system"

    @property
    def check_items(self) -> List[dict]:
        return [
            {
                "code": "BNK-001",
                "name": "银行流水未匹配检查",
                "description": "检查是否存在未与凭证匹配的银行流水",
                "enabled": True
            },
            {
                "code": "BNK-002",
                "name": "银行余额调节检查",
                "description": "检查银行存款余额调节表是否平衡",
                "enabled": True
            }
        ]

    async def execute_check(self, check_code: str, period_year: int, period_month: int) -> CheckResult:
        if check_code == "BNK-001":
            unmatched_count = random.randint(0, 5)
            if unmatched_count == 0:
                return CheckResult(
                    passed=True,
                    message="银行流水已全部匹配",
                    detail=json.dumps({"unmatched_count": 0, "unmatched_amount": 0}, ensure_ascii=False)
                )
            else:
                amount = random.randint(1000, 50000)
                return CheckResult(
                    passed=False,
                    message=f"存在 {unmatched_count} 笔未匹配银行流水，金额合计 {amount}",
                    detail=json.dumps({"unmatched_count": unmatched_count, "unmatched_amount": amount}, ensure_ascii=False)
                )
        elif check_code == "BNK-002":
            balanced = random.choice([True, True, False])
            if balanced:
                return CheckResult(
                    passed=True,
                    message="银行余额调节表平衡",
                    detail=json.dumps({"bank_balance": 1000000, "book_balance": 1000000, "balanced": True}, ensure_ascii=False)
                )
            else:
                diff = random.randint(100, 5000)
                return CheckResult(
                    passed=False,
                    message=f"银行余额调节表不平衡，差异金额 {diff}",
                    detail=json.dumps({"bank_balance": 1000000 + diff, "book_balance": 1000000, "difference": diff}, ensure_ascii=False)
                )
        return CheckResult(passed=True, message="检查项不存在", detail=None)


class MockPurchaseProvider(BaseCheckProvider):
    @property
    def provider_name(self) -> str:
        return "purchase_system"

    @property
    def check_items(self) -> List[dict]:
        return [
            {
                "code": "PUR-001",
                "name": "未开票采购单检查",
                "description": "检查是否存在已收货但未开票的采购订单",
                "enabled": True
            },
            {
                "code": "PUR-002",
                "name": "应付账款暂估检查",
                "description": "检查应付账款暂估科目余额是否合理",
                "enabled": False
            }
        ]

    async def execute_check(self, check_code: str, period_year: int, period_month: int) -> CheckResult:
        if check_code == "PUR-001":
            unbilled_count = random.randint(0, 2)
            if unbilled_count == 0:
                return CheckResult(
                    passed=True,
                    message="所有采购订单均已开票",
                    detail=json.dumps({"unbilled_count": 0, "unbilled_amount": 0}, ensure_ascii=False)
                )
            else:
                amount = random.randint(5000, 100000)
                return CheckResult(
                    passed=False,
                    message=f"存在 {unbilled_count} 份未开票采购单，金额合计 {amount}",
                    detail=json.dumps({"unbilled_count": unbilled_count, "unbilled_amount": amount}, ensure_ascii=False)
                )
        elif check_code == "PUR-002":
            return CheckResult(
                passed=True,
                message="应付账款暂估检查已完成（本检查项当前禁用）",
                detail=json.dumps({"estimated_balance": 500000, "threshold": 1000000}, ensure_ascii=False)
            )
        return CheckResult(passed=True, message="检查项不存在", detail=None)


class MockAssetProvider(BaseCheckProvider):
    @property
    def provider_name(self) -> str:
        return "asset_system"

    @property
    def check_items(self) -> List[dict]:
        return [
            {
                "code": "AST-001",
                "name": "固定资产折旧计提检查",
                "description": "检查本期固定资产折旧是否已计提",
                "enabled": True
            },
            {
                "code": "AST-002",
                "name": "资产变动未记账检查",
                "description": "检查是否存在资产变动未生成凭证",
                "enabled": True
            }
        ]

    async def execute_check(self, check_code: str, period_year: int, period_month: int) -> CheckResult:
        if check_code == "AST-001":
            return CheckResult(
                passed=True,
                message="固定资产折旧已正常计提",
                detail=json.dumps({
                    "total_assets": 150,
                    "depreciation_amount": 250000,
                    "period": f"{period_year}-{period_month:02d}"
                }, ensure_ascii=False)
            )
        elif check_code == "AST-002":
            unposted_count = random.randint(0, 1)
            if unposted_count == 0:
                return CheckResult(
                    passed=True,
                    message="所有资产变动均已记账",
                    detail=json.dumps({"changes_this_period": 3, "unposted_count": 0}, ensure_ascii=False)
                )
            else:
                return CheckResult(
                    passed=False,
                    message=f"存在 {unposted_count} 笔资产变动未记账",
                    detail=json.dumps({"changes_this_period": 3, "unposted_count": unposted_count}, ensure_ascii=False)
                )
        return CheckResult(passed=True, message="检查项不存在", detail=None)


class MockGLProvider(BaseCheckProvider):
    @property
    def provider_name(self) -> str:
        return "gl_system"

    @property
    def check_items(self) -> List[dict]:
        return [
            {
                "code": "GL-001",
                "name": "试算平衡检查",
                "description": "检查本期借贷方发生额是否平衡",
                "enabled": True
            },
            {
                "code": "GL-002",
                "name": "损益类科目结转检查",
                "description": "检查损益类科目是否已结转至本年利润",
                "enabled": True
            },
            {
                "code": "GL-003",
                "name": "凭证完整性检查",
                "description": "检查是否存在未审核、未过账的凭证",
                "enabled": True
            }
        ]

    async def execute_check(self, check_code: str, period_year: int, period_month: int) -> CheckResult:
        if check_code == "GL-001":
            return CheckResult(
                passed=True,
                message="试算平衡检查通过",
                detail=json.dumps({
                    "debit_total": 15000000,
                    "credit_total": 15000000,
                    "balanced": True
                }, ensure_ascii=False)
            )
        elif check_code == "GL-002":
            balanced = random.choice([True, False])
            if balanced:
                return CheckResult(
                    passed=True,
                    message="损益类科目已正确结转",
                    detail=json.dumps({"revenue_balance": 0, "expense_balance": 0, "profit_transferred": 2000000}, ensure_ascii=False)
                )
            else:
                remaining = random.randint(1000, 100000)
                return CheckResult(
                    passed=False,
                    message=f"损益类科目存在未结转余额 {remaining}",
                    detail=json.dumps({"remaining_balance": remaining, "needs_manual_adjustment": True}, ensure_ascii=False)
                )
        elif check_code == "GL-003":
            unapproved = random.randint(0, 2)
            unposted = random.randint(0, 3)
            if unapproved == 0 and unposted == 0:
                return CheckResult(
                    passed=True,
                    message="所有凭证均已审核并过账",
                    detail=json.dumps({"total_vouchers": 250, "unapproved": 0, "unposted": 0}, ensure_ascii=False)
                )
            else:
                return CheckResult(
                    passed=False,
                    message=f"存在 {unapproved} 份未审核凭证、{unposted} 份未过账凭证",
                    detail=json.dumps({"unapproved": unapproved, "unposted": unposted}, ensure_ascii=False)
                )
        return CheckResult(passed=True, message="检查项不存在", detail=None)


PROVIDERS: dict = {
    "expense_system": MockExpenseProvider(),
    "bank_system": MockBankProvider(),
    "purchase_system": MockPurchaseProvider(),
    "asset_system": MockAssetProvider(),
    "gl_system": MockGLProvider(),
}


def get_all_check_items() -> List[dict]:
    items = []
    for provider_name, provider in PROVIDERS.items():
        for item in provider.check_items:
            items.append({
                **item,
                "provider": provider_name
            })
    return items


def get_enabled_check_items() -> List[dict]:
    return [item for item in get_all_check_items() if item.get("enabled", True)]


def get_check_item_by_code(code: str) -> Optional[dict]:
    for item in get_all_check_items():
        if item["code"] == code:
            return item
    return None


async def run_check_item(code: str, period_year: int, period_month: int) -> CheckResult:
    item = get_check_item_by_code(code)
    if not item:
        return CheckResult(passed=False, message=f"检查项 {code} 不存在")
    
    provider = PROVIDERS.get(item["provider"])
    if not provider:
        return CheckResult(passed=False, message=f"检查项 {code} 的提供者不存在")
    
    return await provider.execute_check(code, period_year, period_month)
