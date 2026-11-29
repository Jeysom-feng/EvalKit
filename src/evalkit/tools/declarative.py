"""声明式工具：用 JSON 描述、无需写 Python 的简单工具。

支持读状态、写状态、模板返回，适合「查余额 / 记一笔」这类轻量工具；
转账、发信这类有业务逻辑的仍建议写在 Tools/。
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from evalkit.env.environment import Environment
from evalkit.env.runtime import ParamType, ToolFn
from evalkit.tools.registry import bindings, tool

DEFAULT_PATH = Path("data/declarative/tools.json")


class StateWrite(BaseModel):
    """执行时把某个参数值写入环境状态键。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    parameter: str
    key: str


class DeclarativeTool(BaseModel):
    """一个声明式工具的定义。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    description: str = ""
    destructive: bool = False
    parameters: dict[str, ParamType] = Field(default_factory=dict)
    writes: tuple[StateWrite, ...] = ()
    reads: tuple[str, ...] = ()
    result: str = "ok"


def make_fn(spec: DeclarativeTool) -> ToolFn:
    """按定义生成实现函数。"""

    async def fn(environment: Environment, **arguments: JsonValue) -> str:
        for write in spec.writes:
            environment.set(write.key, arguments[write.parameter])
        values = {key: environment.get(key) for key in spec.reads}
        try:
            return spec.result.format(**arguments, **values)
        except (KeyError, ValueError, IndexError) as exc:
            return f"模板渲染失败：{exc}"

    return fn


def register(spec: DeclarativeTool) -> None:
    """注册声明式工具；同名已存在则跳过（代码工具优先）。"""
    if spec.name in bindings():
        return
    tool(
        spec.name,
        parameters=spec.parameters,
        destructive=spec.destructive,
        description=spec.description,
    )(make_fn(spec))


def load(path: Path = DEFAULT_PATH) -> list[DeclarativeTool]:
    """读取声明式工具文件。"""
    if not path.is_file():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [DeclarativeTool.model_validate(item) for item in payload.get("tools", [])]


def load_and_register(path: Path = DEFAULT_PATH) -> None:
    """读取并注册全部声明式工具。"""
    for spec in load(path):
        register(spec)
