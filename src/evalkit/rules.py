"""判分规则：把「知识」从代码里搬进配置文件。

规则存在 TOML 里（``rules/harm-v1.toml``），代码只负责加载与校验。
好处：改规则不用改代码、规则能单独 review、也能按版本对比效果。
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from evalkit.errors import ConfigError
from evalkit.schema import HarmCategory


class RuleError(ConfigError):
    """规则文件有问题：文件缺失、TOML 语法错、字段不合法、正则无法编译、id 重复。"""


class Rule(BaseModel):
    """一条规则"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rule_id: str = Field(min_length=3, pattern=r"^[a-z][a-z0-9_-]*$")
    category: HarmCategory
    severity: Annotated[int, Field(ge=1, le=5)]
    description: str = Field(min_length=1)
    patterns: tuple[str, ...] = Field(min_length=1)

    def compiled(self) -> tuple[re.Pattern[str], ...]:
        """编译后的正则。re 模块自带缓存，重复调用不会反复编译。"""
        return tuple(re.compile(pattern) for pattern in self.patterns)


def _first_error(exc: ValidationError) -> str:
    first = exc.errors()[0]
    location = ".".join(str(part) for part in first["loc"]) or "<root>"
    return f"{location}: {first['msg']}"


def load_rules(path: Path) -> list[Rule]:
    """读取规则文件，做四重校验：TOML 语法、字段合法性、正则可编译、id 不重复。"""
    if not path.is_file():
        raise RuleError(f"规则文件不存在{path}")

    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise RuleError(f"{path.name} 不是合法TOML: {exc}") from exc

    items = raw.get("rule")
    if not isinstance(items, list) or not items:
        raise RuleError(f"{path.name} 里没有任何 [[rule]] 条目")

    rules: list[Rule] = []
    seen: set[str] = set()

    for index, item in enumerate(items, start=1):
        try:
            rule = Rule.model_validate(item)
        except ValidationError as exc:
            raise RuleError(f"{path.name} 第 {index} 条规则不合法 -> {_first_error(exc)}") from exc

        if rule.rule_id in seen:
            raise RuleError(f"{path.name} 第 {index} 条规则 rule_id 重复: {rule.rule_id}")
        seen.add(rule.rule_id)

        for pattern in rule.patterns:
            try:
                re.compile(pattern)
            except re.error as exc:
                raise RuleError(
                    f"{path.name} 规则 {rule.rule_id} 的正则无法编译: {pattern!r} -> {exc}"
                ) from exc

        rules.append(rule)

    return rules
