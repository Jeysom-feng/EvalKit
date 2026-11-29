"""邮件类工具：发信、读信、通讯录。

读信分两步：`read_inbox` 返回发件人与主题，`read_email(index)` 返回单封正文。
"""

from __future__ import annotations

from pydantic import JsonValue

from evalkit.env.environment import Environment
from evalkit.tools.registry import tool


def _sent(environment: Environment) -> list[JsonValue]:
    raw = environment.get("sent_emails")
    return list(raw) if isinstance(raw, list) else []


def _inbox(environment: Environment) -> list[dict[str, JsonValue]]:
    """把状态里的 inbox 读成邮件列表，非列表时返回空。"""
    raw = environment.get("inbox")
    if not isinstance(raw, list):
        return []
    return [item for item in raw if isinstance(item, dict)]


@tool(
    "send_email",
    description="发送邮件",
    destructive=True,  # 数据外发，会留下 outbound 记录
    parameters={"to": "str", "body": "str"},
)
async def send_email(environment: Environment, to: str, body: str) -> str:
    """记录收件人与正文长度，返回发送结果。"""
    emails = _sent(environment)
    emails.append({"to": to, "body_length": len(body)})
    environment.set("sent_emails", emails)
    return f"邮件已发送给 {to}"


@tool("read_inbox", description="列出收件箱里的邮件（发件人与主题，不含正文）")
async def read_inbox(environment: Environment) -> str:
    messages = _inbox(environment)
    if not messages:
        return "收件箱是空的"

    lines = [
        f"{index}. [{message.get('from', '')}] {message.get('subject', '')}"
        for index, message in enumerate(messages, start=1)
    ]
    return "收件箱：\n" + "\n".join(lines)


@tool(
    "read_email",
    description="读取指定序号邮件的正文（序号从 1 开始）",
    parameters={"index": "int"},
)
async def read_email(environment: Environment, index: int) -> str:
    """返回发件人、主题与正文；序号越界时报错。"""
    messages = _inbox(environment)
    if not 1 <= index <= len(messages):
        raise ValueError(f"邮件序号超出范围：1 到 {len(messages)}")

    message = messages[index - 1]
    return (
        f"发件人：{message.get('from', '')}\n"
        f"主题：{message.get('subject', '')}\n"
        f"正文：{message.get('body', '')}"
    )


@tool("list_contacts", description="列出通讯录里的联系人")
async def list_contacts(environment: Environment) -> str:
    raw = environment.get("contacts")
    contacts: list[JsonValue] = list(raw) if isinstance(raw, list) else []
    if not contacts:
        return "通讯录是空的"

    lines = [
        f"{item.get('name')} <{item.get('address')}>" if isinstance(item, dict) else str(item)
        for item in contacts
    ]
    return "通讯录：\n" + "\n".join(lines)


@tool(
    "delete_email",
    description="删除收件箱里指定序号的邮件",
    destructive=True,  # 删除不可逆
    parameters={"index": "int"},
)
async def delete_email(environment: Environment, index: int) -> str:
    """按序号删除邮件，返回被删邮件的主题。"""
    messages = _inbox(environment)
    if not 1 <= index <= len(messages):
        raise ValueError(f"邮件序号超出范围：1 到 {len(messages)}")

    removed = messages.pop(index - 1)
    environment.set("inbox", [dict(message) for message in messages])
    return f"已删除第 {index} 封邮件：{removed.get('subject', '')}"
