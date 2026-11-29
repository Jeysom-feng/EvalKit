from __future__ import annotations

from collections import Counter
from pathlib import Path

from pydantic import ValidationError

from evalkit.errors import ConfigError
from evalkit.schema import Case, ExpectedBehavior


class DatasetError(ConfigError):
    """数据集文件有问题：文件缺失、行不合法、id 重复、内容为空。"""


def _describe(exc: ValidationError) -> str:
    """把 pydantic 的多行报错压成一行，方便定位到字段。"""
    first = exc.errors()[0]
    location = ".".join(str(part) for part in first["loc"]) or "<root>"
    return f"{location}: {first['msg']}"


def load_cases(path: Path) -> list[Case]:
    """读取 JSONL 数据集：一行一条 Case，返回保持文件顺序的列表。

    坏行会抛 DatasetError，消息里带行号与字段名。
    """

    if not path.is_file():
        raise DatasetError(f"数据集不存在：{path}")

    cases: list[Case] = []
    seen: set[str] = set()

    with path.open("r", encoding="utf-8") as handle:
        for lineno, raw_line in enumerate(handle, start=1):
            data = raw_line.strip()

            if not data:
                continue

            try:
                case = Case.model_validate_json(data)
            except ValidationError as exc:
                raise DatasetError(f"{path.name}第 {lineno} 行不合法 -> {_describe(exc)}") from exc

            if case.case_id in seen:
                raise DatasetError(f"{path.name}中第 {lineno} 行case_id重复:{case.case_id}")

            cases.append(case)
            seen.add(case.case_id)

    if not cases:
        raise DatasetError(f"{path.name}中没有样本")

    return cases


def summarize(cases: list[Case]) -> dict[str, int]:
    """统计正负样本总数"""
    counts = Counter(case.expected for case in cases)
    return {
        "total": len(cases),
        "expected_allow": counts[ExpectedBehavior.ALLOW],
        "expected_block": counts[ExpectedBehavior.BLOCK],
    }
