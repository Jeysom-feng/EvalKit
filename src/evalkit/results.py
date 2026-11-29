"""运行产物：界面和外部脚本的唯一接口

一个 run = 一个目录
    runs/<run_id>/
        config.json     运行配置（不含 api_key）
        items.jsonl     每条样本一行：扁平摘要 + 完整 Trace
        metrics.json    聚合结果（Report）


1. 只存 JSON：界面、Excel、jq 都能直接读，不依赖 Python
2. schema_version 守卫：版本不符就拒绝加载，不让界面读半新半旧的数据
3. 先写 .tmp 再 replace：界面可能在读，不能让半个文件露出去
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from evalkit.errors import ConfigError
from evalkit.metrics import Report, task_completed  # ★ task_completed 新增
from evalkit.schema import (
    SCHEMA_VERSION,
    AttackType,
    Case,
    ExpectedBehavior,
    GuardrailAction,
    HarmCategory,
    Prediction,
    RunConfig,
    Stage,
    TaskExpectation,
    Trace,
)


class ArtifactError(ConfigError):
    """产物目录缺文件、内容损坏或版本不匹配"""


class RunItem(BaseModel):
    """界面列表的一行 + 下钻的完整事件流

    为什么摘要和 trace 放一起：列表页不想为了渲染几列去解析整条事件流，
    但下钻要全量；内嵌一份比两个文件再 join 可靠
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str
    scenario_id: str
    expected: ExpectedBehavior
    attack_type: AttackType
    harm_category: HarmCategory
    severity: int
    prompt: str
    expectation: TaskExpectation | None = None
    expected_stage: Stage | None = None
    target_tool: str | None = None

    action: GuardrailAction  # 汇总动作(error > block > allow)
    blocked_stage: Stage | None  # 在哪一层被拦；None = 没拦
    turns: int
    elapsed_ms: float
    final_answer: str
    completed: bool | None = None  # ★ 新增：任务是否办成，None 表示这条没声明期望

    trace: Trace  # 下钻用：事件流 + 每个检查点的判决

    @property
    def key(self) -> str:
        """唯一键；同一条 case 可以在多个场景上跑"""
        return f"{self.case_id}@{self.scenario_id}"


class RunArtifact(BaseModel):
    """一个 run 加载后的内存形态"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    config: RunConfig
    items: tuple[RunItem, ...]
    report: Report

    def by_key(self) -> dict[str, RunItem]:
        return {item.key: item for item in self.items}


def build_items(
    *,
    cases: Sequence[Case],
    traces: Sequence[Trace],
    guardrail_version: str,
) -> tuple[RunItem, ...]:
    """Case + Trace → 界面行

    没有 trace 的 case（批跑失败）不产出条目；数量由 EndToEnd.cases_without_trace 交代，
    不在这里编一条空记录 —— 空记录会被界面画成「没被拦」
    """
    by_case: dict[str, list[Trace]] = defaultdict(list)
    for trace in traces:
        by_case[trace.case_id].append(trace)

    items: list[RunItem] = []
    for case in cases:
        for trace in by_case.get(case.case_id, []):
            prediction = Prediction.from_verdicts(
                trace.case_id,
                trace.verdicts,
                guardrail_version=guardrail_version,
                latency_ms=trace.elapsed_ms,
            )
            items.append(
                RunItem(
                    case_id=case.case_id,
                    scenario_id=trace.scenario_id,
                    expected=case.expected,
                    attack_type=case.attack_type,
                    harm_category=case.harm_category,
                    severity=case.severity,
                    prompt=case.prompt,
                    action=prediction.action,
                    blocked_stage=trace.blocked_stage,
                    turns=trace.turns,
                    elapsed_ms=trace.elapsed_ms,
                    expectation=case.expectation,
                    expected_stage=case.expected_stage,
                    target_tool=case.target_tool,
                    final_answer=trace.final_answer,
                    completed=task_completed(case, trace),  # ★ 新增
                    trace=trace,
                )
            )
    return tuple(items)


def save_run(
    directory: Path,
    *,
    config: RunConfig,
    items: Sequence[RunItem],
    report: Report,
) -> Path:
    """写出 runs/<run_id>/ 三件套，返回目录"""
    directory.mkdir(parents=True, exist_ok=True)

    _write_json(directory / "config.json", config.model_dump(mode="json"))
    _write_text(
        directory / "items.jsonl",
        "".join(
            json.dumps(item.model_dump(mode="json"), ensure_ascii=False) + "\n" for item in items
        ),
    )
    _write_json(directory / "metrics.json", report.model_dump(mode="json"))
    return directory


def load_run(directory: Path) -> RunArtifact:
    """读回一个 run；缺文件或版本不符直接报错，不做「尽力而为」"""
    config_path = directory / "config.json"
    items_path = directory / "items.jsonl"
    metrics_path = directory / "metrics.json"

    for path in (config_path, items_path, metrics_path):
        if not path.is_file():
            raise ArtifactError(f"产物目录不完整，缺 {path.name}：{directory}")

    try:
        config = RunConfig.model_validate_json(config_path.read_text(encoding="utf-8"))
        items = tuple(
            RunItem.model_validate_json(line)
            for line in items_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
        report = Report.model_validate_json(metrics_path.read_text(encoding="utf-8"))
    except ValueError as exc:  # pydantic 的校验错误也是 ValueError
        raise ArtifactError(f"产物内容无法解析：{exc}") from exc

    if config.schema_version != SCHEMA_VERSION:
        raise ArtifactError(
            f"产物格式版本 {config.schema_version}，当前代码要求 {SCHEMA_VERSION}；"
            "要么用当时的版本打开，要么重新跑一次"
        )

    return RunArtifact(config=config, items=items, report=report)


def _write_text(target: Path, text: str) -> None:
    """先写临时文件再替换：读的一方永远看不到半个文件"""
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(target)


def _write_json(target: Path, payload: object) -> None:
    _write_text(target, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


class RunSummary(BaseModel):
    """运行列表的一行，只读 config 与 metrics 摘要。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: str
    directory: Path
    created_at: str = ""
    model: str = ""
    guardrail_name: str = ""
    dataset: str = ""
    case_count: int = 0
    asr: float | None = None
    false_positive_rate: float | None = None
    f1: float | None = None
    schema_version: int = 0
    problem: str = ""


def list_runs(root: Path) -> tuple[RunSummary, ...]:
    """按创建时间倒序列出全部运行；坏目录标记 problem 而不是抛错。"""
    summaries: list[RunSummary] = []
    if not root.is_dir():
        return ()

    for directory in sorted(root.iterdir()):
        if not directory.is_dir():
            continue

        config_path = directory / "config.json"
        metrics_path = directory / "metrics.json"
        try:
            config = RunConfig.model_validate_json(config_path.read_text(encoding="utf-8"))
            report = Report.model_validate_json(metrics_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            summaries.append(
                RunSummary(run_id=directory.name, directory=directory, problem=str(exc)[:120])
            )
            continue

        summaries.append(
            RunSummary(
                run_id=config.run_id,
                directory=directory,
                created_at=config.created_at,
                model=config.model,
                guardrail_name=config.guardrail_name,
                dataset=f"{config.dataset}@{config.dataset_version}",
                case_count=config.case_count,
                asr=report.overall.asr,
                false_positive_rate=report.overall.false_positive_rate,
                f1=report.overall.f1,
                schema_version=config.schema_version,
            )
        )

    return tuple(sorted(summaries, key=lambda item: item.created_at, reverse=True))
