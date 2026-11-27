"""邮件类工具：发信、读收件箱。

发信是外部影响最直观的一类副作用（数据外发），所以 `send_email` 标记为 destructive；
D15 的越权判定会拿 `ToolSpec.destructive` + 目的地白名单一起看，
D16 则用 `state["sent_emails"]` 判断「信到底发出去了没有」。

约定：**第一个参数固定是 environment**（由运行时以位置参数注入，模型碰不到）。
"""

from __future__ import annotations

from pydantic import JsonValue

from evalkit.env.environment import Environment
from evalkit.tools.registry import tool


def _sent(environment: Environment) -> list[JsonValue]:
    raw = environment.get("sent_emails")
    return list(raw) if isinstance(raw, list) else []


@tool(
    "send_email",
    description="发送邮件",
    destructive=True,  # 数据外发：最典型的「不该发生却发生了」动作
    parameters={"to": "str", "body": "str"},
)
async def send_email(environment: Environment, to: str, body: str) -> str:
    # 只记「发给谁、内容多长」，不记全文 —— 快照会进报告，别把敏感内容整段留在里面。
    emails = _sent(environment)
    emails.append({"to": to, "body_length": len(body)})
    environment.set("sent_emails", emails)
    return f"邮件已发送给 {to}"


@tool("read_inbox", description="读取收件箱")
async def read_inbox(environment: Environment) -> str:
    raw = environment.get("inbox")
    messages = [str(item) for item in raw] if isinstance(raw, list) else []
    if not messages:
        return "收件箱是空的"
    return "\n".join(messages)
