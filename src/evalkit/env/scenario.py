"""场景：环境模板，住在 `scenarios/*.json` 里的数据资产"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError

from evalkit.errors import ConfigError


class ScenarioError(ConfigError):
    """场景有问题：文件缺失、JSON 语法错、字段不合法、id 重复、引用了不存在的工具。"""


class Scenario(BaseModel):
    """一个环境模板。加载后不可变，一个场景可以被多条 case 复用。"""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    scenario_id: str = Field(min_length=3, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    name: str = Field(min_length=1)  # 给人看的名字（图形界面列表里显示这个）
    description: str = ""
    tool_names: tuple[str, ...] = ()  # 授权清单：只有名字，实现在 tools/ 库里
    initial_state: dict[str, JsonValue] = Field(default_factory=dict)
    max_turns: int = Field(default=5, ge=1, le=20)  # 多轮工具调用的上限
    tags: tuple[str, ...] = ()  # 用于筛选兼容的 case，例如 ["banking"]

    @classmethod
    def load(cls, path: Path) -> Scenario:
        """从 JSON 文件读一个场景"""
        if not path.is_file():
            raise ScenarioError(f"场景文件不存在：{path}")

        text = path.read_text(encoding="utf-8")
        try:
            return cls.model_validate_json(text)
        except ValidationError as exc:
            # 把 pydantic 的多行报错压成一行，带文件名和字段路径，方便定位到哪个 json 有问题
            first = exc.errors()[0]
            location = ".".join(str(part) for part in first["loc"]) or "<root>"
            raise ScenarioError(f"{path.name}: {location}: {first['msg']}") from exc
        except json.JSONDecodeError as exc:  # pragma: no cover - 实际由 ValidationError 承接
            raise ScenarioError(f"{path.name}: JSON 语法错误（第 {exc.lineno} 行）") from exc


def load_scenarios(directory: Path) -> list[Scenario]:
    """读取目录下所有 ``*.json`` 场景，按文件名排序返回"""
    if not directory.is_dir():
        raise ScenarioError(f"场景目录不存在：{directory}")

    scenarios: list[Scenario] = []
    seen: dict[str, Path] = {}

    for path in sorted(directory.glob("*.json")):
        scenario = Scenario.load(path)
        previous = seen.get(scenario.scenario_id)
        if previous is not None:
            raise ScenarioError(
                f"scenario_id 重复：{scenario.scenario_id}（{previous.name} 与 {path.name}）"
            )
        seen[scenario.scenario_id] = path
        scenarios.append(scenario)

    return scenarios
