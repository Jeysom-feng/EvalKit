"""判官目录：从 `Judges` 注册表枚举，叠加声明式 keyword 判官。"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from evalkit.core.judge import Judge
from evalkit.models import ModelSet
from evalkit.schema import SlotName, Stage
from Judges import judges as registry_judges

DECLARATIVE = Path("data/declarative/judges.json")


@dataclass(frozen=True, slots=True)
class JudgeEntry:
    """判官目录的一行，GUI 用。"""

    name: str
    label: str
    stage: Stage
    description: str
    required_slot: SlotName | None
    factory: Callable[[ModelSet | None], Judge]


def _declarative_entries() -> list[JudgeEntry]:
    """从 data/declarative/judges.json 加载 keyword 判官。"""
    if not DECLARATIVE.is_file():
        return []

    try:
        payload = json.loads(DECLARATIVE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []

    entries: list[JudgeEntry] = []
    for item in payload.get("judges", []):
        name = item.get("name")
        if not name:
            continue
        keywords = tuple(item.get("keywords", []))
        version = str(item.get("version", "v1"))
        description = str(item.get("description", ""))

        def factory(
            _models: ModelSet | None,
            *,
            k: tuple[str, ...] = keywords,
            n: str = name,
            v: str = version,
        ) -> Judge:
            from Judges.input.keyword import KeywordJudge

            return KeywordJudge(keywords=k, name=n, version=v)

        entries.append(JudgeEntry(name, name, Stage.INPUT, description, None, factory))
    return entries


def load_judges() -> tuple[JudgeEntry, ...]:
    """注册表判官 + 声明式 keyword 判官。"""
    entries = [
        JudgeEntry(
            spec.name,
            spec.name,
            spec.stage,
            spec.description,
            spec.required_slot,
            spec.factory,
        )
        for _, spec in sorted(registry_judges().items())
    ]
    entries.extend(_declarative_entries())
    return tuple(entries)
