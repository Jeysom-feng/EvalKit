"""界面用的加载与写盘封装。"""

from __future__ import annotations

import shutil
from pathlib import Path

from evalkit.errors import ConfigError
from evalkit.results import RunArtifact, RunSummary, list_runs, load_run

RUNS_ROOT = Path("runs")


def load_runs(root: Path = RUNS_ROOT) -> tuple[RunSummary, ...]:
    """读取运行列表。"""
    return list_runs(root)


def load_artifact(root: Path, run_id: str) -> RunArtifact:
    """读取一次运行的完整产物。"""
    return load_run(root / run_id)


def delete_run(root: Path, run_id: str) -> None:
    """删除一次运行的产物；只允许删 runs/ 下的一级子目录。"""
    base = root.resolve()
    target = (base / run_id).resolve()

    if target.parent != base:
        raise ConfigError(f"只能删除 {base} 下的一级目录，拒绝 {run_id}")
    if not target.is_dir():
        return

    shutil.rmtree(target)
