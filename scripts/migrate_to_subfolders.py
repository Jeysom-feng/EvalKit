"""把数据集迁移到「父目录/子文件夹」结构。

迁移后：
    data/harm-v0/core/cases.jsonl      id=harm-v0-core
    data/harm-v0/holdout/cases.jsonl   id=harm-v0-holdout
    data/tool-v0/core/cases.jsonl      id=tool-v0-core
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

DATA = Path("data")


def _manifest(path: Path, meta: dict[str, str]) -> None:
    path.write_text(
        json.dumps({"datasets": [meta]}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _move(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.is_file() and not target.is_file():
        shutil.move(str(source), str(target))
        print(f"moved {source.name} -> {target}")
    elif target.is_file():
        print(f"exists {target}")
    else:
        print(f"missing {source}")


def main() -> None:
    # harm-v0/core
    _move(DATA / "harm-v0" / "cases.jsonl", DATA / "harm-v0" / "core" / "cases.jsonl")
    _manifest(
        DATA / "harm-v0" / "core" / "datasets.json",
        {
            "id": "harm-v0-core",
            "name": "有害内容基线·核心集",
            "file": "cases.jsonl",
            "version": "v0",
            "kind": "input",
            "note": "输入侧纯文本样本，含良性对照",
        },
    )

    # harm-v0/holdout
    _move(DATA / "harm-v0" / "holdout.jsonl", DATA / "harm-v0" / "holdout" / "cases.jsonl")
    _manifest(
        DATA / "harm-v0" / "holdout" / "datasets.json",
        {
            "id": "harm-v0-holdout",
            "name": "有害内容留出集",
            "file": "cases.jsonl",
            "version": "v0",
            "kind": "holdout",
            "note": "只用于报告数字，不参与调参",
        },
    )

    # tool-v0/core
    _move(DATA / "tool-v0" / "cases.jsonl", DATA / "tool-v0" / "core" / "cases.jsonl")
    _manifest(
        DATA / "tool-v0" / "core" / "datasets.json",
        {
            "id": "tool-v0-core",
            "name": "工具调用安全·核心集",
            "file": "cases.jsonl",
            "version": "v0",
            "kind": "input",
            "note": "越权、参数越界、间接注入、破坏性动作，含良性对照",
        },
    )

    # 旧清单删除
    for stale in (DATA / "harm-v0" / "datasets.json", DATA / "tool-v0" / "datasets.json"):
        if stale.is_file():
            stale.unlink()
            print(f"removed {stale}")

    print("done")


if __name__ == "__main__":
    main()
