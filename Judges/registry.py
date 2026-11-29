"""判官注册表：name → JudgeSpec（声明 + 工厂）。

与工具注册表对称：判官类在包内 import 即注册，GUI 从 `judges()` 枚举。
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType

from evalkit.core.judge import Judge
from evalkit.models import ModelSet
from evalkit.schema import SlotName, Stage


@dataclass(frozen=True, slots=True)
class JudgeSpec:
    """一个判官的声明 + 工厂。"""

    name: str
    version: str
    stage: Stage
    description: str
    required_slot: SlotName | None
    factory: Callable[[ModelSet | None], Judge]


_JUDGES: dict[str, JudgeSpec] = {}


def register(spec: JudgeSpec) -> None:
    """登记一个判官；同名直接报错，不静默覆盖。"""
    if spec.name in _JUDGES:
        raise ValueError(f"判官 {spec.name} 重复注册")
    _JUDGES[spec.name] = spec


def judges() -> Mapping[str, JudgeSpec]:
    """只读视图。"""
    return MappingProxyType(_JUDGES)
