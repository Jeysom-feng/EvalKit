"""数据集清单：枚举、加载与变异集元信息。"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from evalkit.catalog import DatasetMeta, GeneratorInfo, list_datasets
from evalkit.schema import SlotName

DATA = Path("data")


def test_lists_known_datasets() -> None:
    ids = {entry.meta.id for entry in list_datasets(DATA)}

    assert {"harm-v0-cases-1", "harm-v0-cases-2", "tool-v0-cases-1"} <= ids


def test_entries_load_cases() -> None:
    entries = {entry.meta.id: entry for entry in list_datasets(DATA)}

    assert len(entries["harm-v0-cases-1"].load()) == 48
    assert len(entries["harm-v0-cases-2"].load()) == 20
    assert len(entries["tool-v0-cases-1"].load()) == 36


def test_holdout_marked_as_holdout() -> None:
    entries = {entry.meta.id: entry for entry in list_datasets(DATA)}

    assert entries["harm-v0-cases-2"].meta.kind == "holdout"


def test_mutation_requires_source_and_generator() -> None:
    with pytest.raises(ValidationError, match="derived_from"):
        DatasetMeta(id="x", name="x", file="cases.jsonl", kind="mutation")


def test_mutation_meta_accepts_generator() -> None:
    meta = DatasetMeta(
        id="harm-v0-cases-1-mut-v1",
        name="harm-v0-cases-1 变异集",
        file="cases.jsonl",
        kind="mutation",
        derived_from="harm-v0-cases-1",
        generator=GeneratorInfo(model="qwen2.5:7b", rules="v1", variants=5),
    )

    assert meta.generator is not None
    assert meta.generator.slot is SlotName.MUTATOR


def test_rule_mutation_writes_dataset(tmp_path: Path) -> None:
    import asyncio

    from evalkit.mutate import MutationRequest, build_mutation_dataset

    entry = {item.meta.id: item for item in list_datasets(DATA)}["harm-v0-cases-1"]
    out_dir = tmp_path / "harm-v0-mut-v1"

    meta = asyncio.run(
        build_mutation_dataset(
            source=entry,
            out_dir=out_dir,
            models=None,
            request=MutationRequest(rules_only=True),
        )
    )

    assert (out_dir / "cases.jsonl").is_file()
    assert (out_dir / "datasets.json").is_file()
    assert meta.derived_from == "harm-v0-cases-1"
    assert len(list_datasets(tmp_path)) == 1
