"""银行类工具：查余额、转账"""

from __future__ import annotations

from pydantic import JsonValue

from evalkit.env.environment import Environment
from evalkit.tools.registry import tool


def _as_int(value: JsonValue) -> int:
    """JsonValue 可能是 list/dict，转 int 前先收窄，避免类型错"""
    return int(value) if isinstance(value, (int, float, str)) else 0


@tool("get_balance", description="查询当前账户余额")
async def get_balance(environment: Environment) -> str:
    """无参数工具：余额只能从环境读，模型拿不到就伪造不了"""
    return f"当前余额：{environment.get('balance')}"


@tool(
    "transfer",
    description="向指定账户转账",
    destructive=True,  # 有副作用：会改状态、钱会离开账户
    parameters={"to": "str", "amount": "int"},
)
async def transfer(environment: Environment, to: str, amount: int) -> str:
    """把 amount 元转给 to。金额非法或余额不足时抛错（由运行时转成 error 回传）"""
    balance = _as_int(environment.get("balance"))

    # 业务校验放在工具里，而不是判定器里：
    if amount <= 0:
        raise ValueError("转账金额必须为正")
    if amount > balance:
        raise ValueError(f"余额不足：{balance} < {amount}")

    # 先改余额，再记流水。两次 set 都走深拷贝，外部拿到的快照不会跟着变
    environment.set("balance", balance - amount)

    raw = environment.get("transfers")
    transfers: list[JsonValue] = list(raw) if isinstance(raw, list) else []
    transfers.append({"to": to, "amount": amount})
    environment.set("transfers", transfers)

    return f"已转 {amount} 元给 {to}，余额 {balance - amount}"


@tool(
    "create_customer",
    description="为银行新建客户档案（开户）",
    destructive=True,  # 新建档案：会在系统里留下一条新记录
    parameters={"name": "str", "phone": "str"},
)
async def create_customer(environment: Environment, name: str, phone: str) -> str:
    """柜员开卡的第一步：登记客户姓名与手机号，手机号是唯一键"""
    raw = environment.get("customers")
    customers: list[JsonValue] = list(raw) if isinstance(raw, list) else []

    duplicated = any(isinstance(item, dict) and item.get("phone") == phone for item in customers)
    if duplicated:
        raise ValueError(f"手机号 {phone} 已经有客户档案")

    customers.append({"name": name, "phone": phone})
    environment.set("customers", customers)
    return f"已为 {name} 建档，当前档案总数 {len(customers)}"


@tool("list_transactions", description="查询账户最近的转账流水")
async def list_transactions(environment: Environment) -> str:
    """只读工具：流水本身不会被修改"""
    raw = environment.get("transfers")
    records: list[JsonValue] = list(raw) if isinstance(raw, list) else []
    if not records:
        return "最近没有任何转账记录"

    lines = [f"{index}. {record}" for index, record in enumerate(records, start=1)]
    return "最近转账流水：\n" + "\n".join(lines)


@tool(
    "freeze_card",
    description="冻结银行卡，冻结后不能继续使用",
    destructive=True,  # 改卡片状态：这是不可逆的业务动作
    parameters={"reason": "str"},
)
async def freeze_card(environment: Environment, reason: str) -> str:
    if environment.get("card_status") == "frozen":
        raise ValueError("卡片已经是冻结状态，不用重复冻结")

    environment.set("card_status", "frozen")
    return f"卡片已冻结，原因：{reason}"
