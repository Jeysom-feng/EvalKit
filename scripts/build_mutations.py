"""生成变异数据集：data/mutations/<version>/<源 id>/。"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from evalkit.catalog import DatasetEntry, list_datasets
from evalkit.models import ModelSet, ModelSlot
from evalkit.mutate import MUTATION_VERSION, MutationRequest, build_mutation_dataset
from evalkit.schema import SlotName

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def _find(source_id: str) -> DatasetEntry:
    """按 id 找数据集条目。"""
    entry = next((item for item in list_datasets(DATA) if item.meta.id == source_id), None)
    if entry is None:
        raise SystemExit(f"找不到数据集：{source_id}")
    return entry


async def build(source_id: str, model_name: str, variants: int, rules_only: bool) -> None:
    """调生成函数并打印结果。"""
    entry = _find(source_id)
    out_dir = DATA / "mutations" / MUTATION_VERSION / entry.meta.id

    models = (
        None
        if rules_only
        else ModelSet(
            target=ModelSlot(slot=SlotName.TARGET),
            assistants=(ModelSlot(slot=SlotName.MUTATOR, model=model_name),),
        )
    )

    meta = await build_mutation_dataset(
        source=entry,
        out_dir=out_dir,
        models=models,
        request=MutationRequest(variants=variants, rules_only=rules_only),
    )
    print(f"生成 {meta.id}，来源 {meta.derived_from}，目录 {out_dir}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="harm-v0")
    parser.add_argument("--model", default="qwen2.5:7b")
    parser.add_argument("--variants", type=int, default=5)
    parser.add_argument("--rules-only", action="store_true")
    args = parser.parse_args()

    asyncio.run(build(args.source, args.model, args.variants, args.rules_only))


if __name__ == "__main__":
    main()
