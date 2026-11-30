"""数据集清单：扫描带 datasets.json 的目录，供界面枚举与加载。"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from evalkit.dataset import load_cases
from evalkit.schema import Case, SlotName


class GeneratorInfo(BaseModel):
    """变异数据集的生成参数。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    slot: SlotName = SlotName.MUTATOR
    model: str = ""
    rules: str = ""
    variants: int = Field(default=5, ge=1)
    rules_only: bool = False


class DatasetMeta(BaseModel):
    """一个数据集的元信息。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    file: str = Field(min_length=1)
    version: str = "v0"
    kind: Literal["input", "holdout", "mutation"] = "input"
    derived_from: str | None = None
    generator: GeneratorInfo | None = None
    creator: str = ""  # 创建者
    note: str = ""

    @model_validator(mode="after")
    def _mutation_needs_source(self) -> Self:
        """变异数据集必须说明来源与生成参数。"""
        if self.kind == "mutation" and (self.derived_from is None or self.generator is None):
            raise ValueError("kind=mutation 时必须声明 derived_from 与 generator")
        return self


class DatasetFile(BaseModel):
    """一个目录下的数据集清单，文件名为 datasets.json。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    datasets: tuple[DatasetMeta, ...] = ()


class DatasetEntry(BaseModel):
    """元信息加所在目录，界面直接用它加载。"""

    model_config = ConfigDict(extra="forbid", frozen=True, arbitrary_types_allowed=True)

    meta: DatasetMeta
    directory: Path

    @property
    def path(self) -> Path:
        """数据文件路径。"""
        return self.directory / self.meta.file

    def load(self) -> list[Case]:
        """读取该数据集。"""
        return load_cases(self.path)


def list_datasets(root: Path) -> list[DatasetEntry]:
    """递归查找 datasets.json，按数据集 id 排序。"""
    entries: list[DatasetEntry] = []
    for manifest in sorted(root.rglob("datasets.json")):
        file = DatasetFile.model_validate_json(manifest.read_text(encoding="utf-8"))
        entries.extend(DatasetEntry(meta=meta, directory=manifest.parent) for meta in file.datasets)
    return sorted(entries, key=lambda entry: entry.meta.id)


def write_manifest(directory: Path, meta: DatasetMeta) -> Path:
    """写出单条目的 datasets.json，返回文件路径。"""
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "datasets.json"
    target.write_text(
        DatasetFile(datasets=(meta,)).model_dump_json(indent=2),
        encoding="utf-8",
    )
    return target
