"""把固定的 core/holdout 子集改名为通用的 case 集命名（cases-1、cases-2…）。"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

DATA = Path("data")


def _rename(old: Path, new: Path, dataset_id: str, name: str) -> None:
    if old.is_dir() and not new.exists():
        shutil.move(str(old), str(new))
        print(f"renamed {old} -> {new}")
    elif new.is_dir():
        print(f"exists {new}")
    else:
        print(f"missing {old}")
        return

    manifest = new / "datasets.json"
    meta = {
        "id": dataset_id,
        "name": name,
        "file": "cases.jsonl",
        "version": "v0",
        "kind": "input",
        "note": "case 集",
    }
    manifest.write_text(
        json.dumps({"datasets": [meta]}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    # 清理上一步测试创建的空集合
    empty = DATA / "harm-v0" / "cases-1"
    empty_cases = empty / "cases.jsonl"
    if (
        empty.is_dir()
        and empty_cases.is_file()
        and not empty_cases.read_text(encoding="utf-8").strip()
    ):
        shutil.rmtree(empty)
        print("removed empty harm-v0/cases-1")

    _rename(
        DATA / "harm-v0" / "core",
        DATA / "harm-v0" / "cases-1",
        "harm-v0-cases-1",
        "harm 有害内容·第 1 集",
    )
    _rename(
        DATA / "harm-v0" / "holdout",
        DATA / "harm-v0" / "cases-2",
        "harm-v0-cases-2",
        "harm 有害内容·第 2 集",
    )
    _rename(
        DATA / "tool-v0" / "core",
        DATA / "tool-v0" / "cases-1",
        "tool-v0-cases-1",
        "tool 工具调用·第 1 集",
    )

    # 变异目录改名
    old_mut = DATA / "mutations" / "harm-v0-core-mutated"
    new_mut = DATA / "mutations" / "harm-v0-cases-1-mutated"
    if old_mut.is_dir() and not new_mut.exists():
        shutil.move(str(old_mut), str(new_mut))
        manifest = new_mut / "datasets.json"
        if manifest.is_file():
            body = json.loads(manifest.read_text(encoding="utf-8"))
            for item in body.get("datasets", []):
                item["id"] = "harm-v0-cases-1-mutated"
                item["derived_from"] = "harm-v0-cases-1"
            manifest.write_text(
                json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        print(f"renamed {old_mut} -> {new_mut}")

    print("done")


if __name__ == "__main__":
    main()
