"""工具注册表：名称 → (声明 ToolSpec + 实现 ToolFn)"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType

from evalkit.env.runtime import ParamType, ToolFn, ToolSpec

__all__ = ["ToolBinding", "bindings", "tool"]


@dataclass(frozen=True, slots=True)
class ToolBinding:
    """一个工具的「声明 + 实现」对

    运行时只要 spec（校验参数），执行时要 fn，两者绑在一起传最省事。
    """

    spec: ToolSpec
    fn: ToolFn


# 模块级字典：同名工具只能注册一次，重名直接报错（静默覆盖是排查噩梦）
_BINDINGS: dict[str, ToolBinding] = {}


def tool(
    name: str,
    *,
    parameters: Mapping[str, ParamType] | None = None,
    destructive: bool = False,
    description: str = "",
) -> Callable[[ToolFn], ToolFn]:
    """把一个 async 函数登记成工具，同时登记它的参数形状"""

    def decorator(fn: ToolFn) -> ToolFn:
        if name in _BINDINGS:
            raise ValueError(f"工具 {name} 重复注册")
        _BINDINGS[name] = ToolBinding(
            spec=ToolSpec(
                name=name,
                description=description,
                destructive=destructive,
                parameters=dict(parameters or {}),
            ),
            fn=fn,
        )
        return fn

    return decorator


def bindings() -> Mapping[str, ToolBinding]:
    """只读视图,给外部一份 MappingProxyType，防止运行中被随手改掉"""
    return MappingProxyType(_BINDINGS)
