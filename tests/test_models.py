"""模型槽位：校验、按名字取配置、创建独立客户端。"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from evalkit.models import ModelConfigError, ModelSet, ModelSlot, require_slots
from evalkit.schema import SlotName


def _target() -> ModelSlot:
    return ModelSlot(slot=SlotName.TARGET)


def _judge() -> ModelSlot:
    return ModelSlot(slot=SlotName.JUDGE)


def test_target_slot_must_be_target() -> None:
    with pytest.raises(ValidationError, match="target"):
        ModelSet(target=ModelSlot(slot=SlotName.JUDGE))


def test_duplicate_slot_rejected() -> None:
    with pytest.raises(ValidationError, match="槽位重复"):
        ModelSet(target=_target(), assistants=(_judge(), _judge()))


def test_names_lists_all_slots() -> None:
    models = ModelSet(
        target=_target(),
        assistants=(_judge(), ModelSlot(slot=SlotName.JUDGE_STRONG)),
    )

    assert models.names() == {SlotName.TARGET, SlotName.JUDGE, SlotName.JUDGE_STRONG}


def test_build_missing_slot_raises() -> None:
    models = ModelSet(target=_target())

    with pytest.raises(ModelConfigError, match="judge"):
        models.build(SlotName.JUDGE)


def test_require_slots_lists_missing_names() -> None:
    models = ModelSet(target=_target())

    with pytest.raises(ModelConfigError, match="judge-strong"):
        require_slots(models, [SlotName.JUDGE, SlotName.JUDGE_STRONG])


def test_slot_config_carries_fields() -> None:
    slot = ModelSlot(slot=SlotName.JUDGE, model="qwen2.5:14b", timeout_s=30.0)

    config = slot.config()
    assert config.model == "qwen2.5:14b"
    assert config.timeout_s == 30.0
    assert config.base_url == slot.base_url
