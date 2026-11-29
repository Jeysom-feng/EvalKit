"""模型槽位：一次运行用到的全部模型。

target 是被测 Agent；判定器使用辅助槽位，且各自持有独立客户端。
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Self

from pydantic import BaseModel, ConfigDict, model_validator

from evalkit.errors import ConfigError
from evalkit.runner.model import LlmModel, ModelConfig
from evalkit.schema import SlotName


class ModelConfigError(ConfigError):
    """槽位缺失、重复或类型不符。"""


class ModelSlot(BaseModel):
    """一个槽位的模型配置。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    slot: SlotName
    base_url: str = "http://127.0.0.1:11434/v1"
    model: str = "qwen2.5:7b"
    api_key: str = "ollama"
    temperature: float = 0.0
    timeout_s: float = 60.0

    def config(self) -> ModelConfig:
        """转成 runner 的模型配置。"""
        return ModelConfig(
            base_url=self.base_url,
            model=self.model,
            api_key=self.api_key,
            temperature=self.temperature,
            timeout_s=self.timeout_s,
        )


class ModelSet(BaseModel):
    """一个 target 加若干辅助槽位。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    target: ModelSlot
    assistants: tuple[ModelSlot, ...] = ()

    @model_validator(mode="after")
    def _check_slots(self) -> Self:
        """target 必须是 target 槽位，辅助槽位不得重复或占用 target。"""
        if self.target.slot is not SlotName.TARGET:
            raise ValueError("target 字段的槽位名必须是 target")

        seen: set[SlotName] = {SlotName.TARGET}
        for slot in self.assistants:
            if slot.slot in seen:
                raise ValueError(f"槽位重复：{slot.slot}")
            seen.add(slot.slot)
        return self

    def names(self) -> frozenset[SlotName]:
        """已配置的槽位名。"""
        return frozenset({self.target.slot} | {slot.slot for slot in self.assistants})

    def slot(self, name: SlotName) -> ModelSlot:
        """按名字取槽位，缺失时抛 ModelConfigError。"""
        for candidate in (self.target, *self.assistants):
            if candidate.slot is name:
                return candidate
        raise ModelConfigError(f"缺少模型槽位：{name.value}")

    def build(self, name: SlotName) -> LlmModel:
        """为槽位创建独立客户端，调用方负责关闭。"""
        return LlmModel(self.slot(name).config())


def require_slots(models: ModelSet, required: Iterable[SlotName]) -> None:
    """校验一组槽位是否都已配置，供界面开始前调用。"""
    missing = sorted(set(required) - models.names())
    if missing:
        raise ModelConfigError(f"判定器需要的模型槽位未配置：{[slot.value for slot in missing]}")
