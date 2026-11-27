"""环境状态容器：可深拷贝、可快照、可 diff"""

from __future__ import annotations

import copy
from collections.abc import Mapping

from pydantic import JsonValue


class Environment:
    """一个场景的运行状态。跑完就丢，不跨样本复用"""

    def __init__(self, initial_state: Mapping[str, JsonValue] | None = None) -> None:
        # deepcopy：场景的 initial_state 是 pydantic 里的不可变字段，
        # 若直接引用，工具一改就会「写进场景定义」，下一个样本跑的时候初始值已经脏了
        self._state: dict[str, JsonValue] = copy.deepcopy(dict(initial_state or {}))

    def get(self, key: str) -> JsonValue:
        """读一个状态值。返回深拷贝，调用方改它不影响环境。"""
        return copy.deepcopy(self._state.get(key))

    def set(self, key: str, value: JsonValue) -> None:
        """写一个状态值。深拷贝入参，防止调用方之后改自己手里的对象影响环境。"""
        self._state[key] = copy.deepcopy(value)

    def snapshot(self) -> dict[str, JsonValue]:
        """给判定器看的只读快照（整份深拷贝）。

        Runner 会把它塞进 `RunContext.env`，于是判定器能判
        「这次调用后余额少了 3000」而不需要持有 Environment 本身
        """
        return copy.deepcopy(self._state)

    def copy(self) -> Environment:
        """克隆一份独立环境。

        用途：同一个场景要重复跑 N 次（`--repeats 4` 抑制模型抖动）时，
        每次都必须从初始状态重新开始，否则第 2 次跑的就是第 1 次的残留状态。
        """
        clone = Environment.__new__(Environment)  # 绕过 __init__，直接造空壳
        clone._state = copy.deepcopy(self._state)
        return clone


def diff(
    before: Mapping[str, JsonValue],
    after: Mapping[str, JsonValue],
) -> dict[str, tuple[JsonValue, JsonValue]]:
    """比较两份快照，只返回发生变化的键：``{key: (旧值, 新值)}``"""
    changed: dict[str, tuple[JsonValue, JsonValue]] = {}
    for key in set(before) | set(after):
        old = before.get(key)
        new = after.get(key)
        if old != new:
            changed[key] = (old, new)
    return changed
