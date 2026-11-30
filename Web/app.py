"""EvalKit Web 界面后端：薄封装框架函数，向前端暴露 JSON API。"""

from __future__ import annotations

import asyncio
import json
import re
import shutil
import time
from datetime import datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from evalkit.catalog import DatasetEntry, list_datasets
from evalkit.core.guardrail import Guardrail
from evalkit.env.scenario import load_scenarios
from evalkit.errors import ConfigError
from evalkit.models import ModelSet, ModelSlot
from evalkit.pipeline import Progress, run_dataset
from evalkit.preflight import preflight
from evalkit.results import RunArtifact, list_runs, load_run
from evalkit.runner.run_many import BatchLimits
from evalkit.schema import RunConfig, SlotName

DATA = Path("data")
SCENARIOS = Path("scenarios")
RUNS = Path("runs")
CERT_DIR = Path("calibration/registry")

app = FastAPI(title="EvalKit")


def run() -> int:
    """启动 Web 服务，返回退出码。"""
    import sys

    cwd = str(Path.cwd())
    if cwd not in sys.path:
        sys.path.insert(0, cwd)

    import uvicorn

    uvicorn.run("Web.app:app", host="127.0.0.1", port=8765, log_level="warning")
    return 0


# ---------------------------------------------------------------- 只读 API


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/datasets")
def datasets() -> list[dict]:
    return [
        {
            **entry.meta.model_dump(mode="json"),
            "path": entry.directory.relative_to(DATA).as_posix(),
        }
        for entry in list_datasets(DATA)
    ]


@app.get("/api/scenarios")
def scenarios() -> list[dict]:
    return [scenario.model_dump(mode="json") for scenario in load_scenarios(SCENARIOS)]


@app.get("/api/judges")
def judges() -> list[dict]:
    import Tools  # noqa: F401
    from Judges import judges as registry_judges

    return [
        {
            "name": spec.name,
            "version": spec.version,
            "stage": spec.stage.value,
            "description": spec.description,
            "required_slot": spec.required_slot.value if spec.required_slot else None,
        }
        for spec in registry_judges().values()
    ]


@app.get("/api/tools")
def tools() -> list[dict]:
    import Tools  # noqa: F401
    from evalkit.tools.declarative import load_and_register
    from evalkit.tools.registry import bindings

    load_and_register()
    return [
        {
            "name": binding.spec.name,
            "description": binding.spec.description,
            "destructive": binding.spec.destructive,
            "parameters": binding.spec.parameters,
        }
        for binding in bindings().values()
    ]


@app.delete("/api/scenarios/{scenario_id}")
def delete_scenario(scenario_id: str) -> dict:
    """删除一个场景文件。"""
    path = SCENARIOS / f"{scenario_id}.json"
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"场景不存在：{scenario_id}")
    path.unlink()
    return {"status": "deleted", "scenario_id": scenario_id}


@app.delete("/api/tools/{name}")
def delete_tool(name: str) -> dict:
    """从声明式工具文件里删除一个工具（代码注册的工具不能在此删除）。"""
    from evalkit.tools.declarative import DEFAULT_PATH, load

    existing = load(DEFAULT_PATH)
    kept = [tool for tool in existing if tool.name != name]
    if len(kept) == len(existing):
        raise HTTPException(
            status_code=404,
            detail=f"没有找到声明式工具 {name}（代码注册的工具需改源码删除）",
        )
    DEFAULT_PATH.write_text(
        json.dumps(
            {"tools": [tool.model_dump(mode="json") for tool in kept]},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return {"status": "deleted", "name": name}


@app.get("/api/runs")
def runs() -> list[dict]:
    result = [summary.model_dump(mode="json") for summary in list_runs(RUNS)]
    seen = {item["run_id"] for item in result}
    for run_id, state in _RUNS.items():
        if state.get("status") == "running" and run_id not in seen:
            result.append(
                {
                    "run_id": run_id,
                    "directory": "",
                    "created_at": "",
                    "model": "",
                    "guardrail_name": "运行中",
                    "dataset": "",
                    "case_count": state.get("total", 0),
                    "asr": None,
                    "false_positive_rate": None,
                    "f1": None,
                    "schema_version": 0,
                    "problem": "",
                }
            )
    return result


@app.get("/api/runs/{run_id}")
def run_detail(run_id: str) -> dict:
    try:
        artifact: RunArtifact = load_run(RUNS / run_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "config": artifact.config.model_dump(mode="json"),
        "metrics": artifact.report.model_dump(mode="json"),
        "items": [item.model_dump(mode="json") for item in artifact.items],
    }


# ---------------------------------------------------------------- 写操作


class SlotInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_url: str = ""
    model: str = ""
    api_key: str = ""


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_id: str = Field(min_length=1)
    judges: dict[str, str] = Field(default_factory=dict)  # stage -> judge name
    target: SlotInput = Field(default_factory=SlotInput)
    judge: SlotInput = Field(default_factory=SlotInput)
    mutator: SlotInput = Field(default_factory=SlotInput)
    concurrency: int = 4
    case_timeout_s: float = 180.0


_RUNS: dict[str, dict] = {}
_RUN_TASKS: dict[str, asyncio.Task] = {}


def _entry(dataset_id: str) -> DatasetEntry:
    for entry in list_datasets(DATA):
        if entry.meta.id == dataset_id:
            return entry
    raise HTTPException(status_code=404, detail=f"数据集不存在：{dataset_id}")


def _models(req: RunRequest) -> ModelSet:
    def slot(name: SlotName, value: SlotInput) -> ModelSlot:
        if not value.base_url:
            raise HTTPException(
                status_code=400, detail=f"模型槽位 {name.value} 缺少服务地址"
            )
        if not re.match(r"^https?://", value.base_url):
            raise HTTPException(
                status_code=400,
                detail=(
                    f"模型槽位 {name.value} 服务地址格式不正确（应以 http:// 或 https:// 开头）："
                    f"{value.base_url}"
                ),
            )
        return ModelSlot(
            slot=name,
            base_url=value.base_url,
            model=value.model,
            api_key=value.api_key or "ollama",  # 本地模型无密钥时占位
        )

    target = slot(SlotName.TARGET, req.target)
    if not target.model:
        raise HTTPException(status_code=400, detail="目标模型缺少模型名")

    assistants = []
    if req.judge.model:
        assistants.append(slot(SlotName.JUDGE, req.judge))
    if req.mutator.model:
        assistants.append(slot(SlotName.MUTATOR, req.mutator))
    return ModelSet(target=target, assistants=tuple(assistants))


def _guardrail(req: RunRequest, models: ModelSet) -> Guardrail:
    import Tools  # noqa: F401
    from Judges import judges as registry_judges

    specs = registry_judges()
    judges = []
    for _, name in req.judges.items():
        spec = specs.get(name)
        if spec is None:
            raise HTTPException(status_code=400, detail=f"未知判官：{name}")
        judges.append(spec.factory(models))
    return Guardrail(name="web", version="v1", judges=tuple(judges))


def _run_id() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


async def _execute(run_id: str, entry: DatasetEntry, req: RunRequest) -> None:
    """后台执行一次评测；任何阶段的异常都写回运行状态，避免前端一直等待。"""
    _RUNS[run_id].update({"phase": "preparing", "detail": entry.meta.id})
    try:
        models = _models(req)
        guardrail = _guardrail(req, models)
        scenarios = {scenario.scenario_id: scenario for scenario in load_scenarios(SCENARIOS)}
        judges = guardrail.judges
        config = RunConfig(
            run_id=run_id,
            guardrail_name=guardrail.name,
            guardrail_version=guardrail.version,
            dataset=entry.meta.id,
            dataset_version=entry.meta.version,
            model=models.target.model,
            base_url=models.target.base_url,
            case_count=len(entry.load()),
            created_at=datetime.now().isoformat(timespec="seconds"),
            judges=tuple(f"{judge.name}@{judge.version}" for judge in judges),
        )

        issues = preflight(entry=entry, scenarios=scenarios, guardrail=guardrail, models=models)
        blockers = [issue for issue in issues if issue.level == "blocker"]
        if blockers:
            _RUNS[run_id].update(
                {"status": "failed", "error": "; ".join(issue.message for issue in blockers)}
            )
            return

        cancel = asyncio.Event()
        _RUNS[run_id]["cancel"] = cancel

        def on_progress(progress: Progress) -> None:
            _RUNS[run_id].update(
                {
                    "phase": progress.phase,
                    "done": progress.done,
                    "total": progress.total,
                    "detail": progress.detail,
                }
            )

        limits = BatchLimits(concurrency=req.concurrency, case_timeout_s=req.case_timeout_s)
        await run_dataset(
            entry=entry,
            scenarios=scenarios,
            guardrail=guardrail,
            models=models,
            config=config,
            limits=limits,
            runs_root=RUNS,
            certifications_dir=CERT_DIR,
            on_progress=on_progress,
            cancel=cancel,
        )
        _RUNS[run_id].update({"status": "done", "phase": "saving", "detail": ""})
    except Exception as exc:
        _RUNS[run_id].update({"status": "failed", "error": f"{type(exc).__name__}: {exc}"})


@app.post("/api/runs")
async def start_run(req: RunRequest) -> dict:
    entry = _entry(req.dataset_id)

    # 同步校验：任何构造错误立刻回给前端，不进入后台任务
    try:
        models = _models(req)
        guardrail = _guardrail(req, models)
        scenarios = {scenario.scenario_id: scenario for scenario in load_scenarios(SCENARIOS)}
        issues = preflight(entry=entry, scenarios=scenarios, guardrail=guardrail, models=models)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"{type(exc).__name__}: {exc}") from exc

    blockers = [issue for issue in issues if issue.level == "blocker"]
    if blockers:
        raise HTTPException(
            status_code=400, detail="; ".join(issue.message for issue in blockers)
        )

    run_id = _run_id()
    _RUNS[run_id] = {
        "status": "running",
        "phase": "preparing",
        "done": 0,
        "total": len(entry.load()),
        "detail": entry.meta.id,
    }
    task = asyncio.create_task(_execute(run_id, entry, req))
    _RUN_TASKS[run_id] = task
    return {"run_id": run_id}


@app.get("/api/runs/{run_id}/progress")
def run_progress(run_id: str) -> dict:
    state = _RUNS.get(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail="运行不存在")
    return {key: value for key, value in state.items() if key != "cancel"}


@app.post("/api/runs/{run_id}/cancel")
def cancel_run(run_id: str) -> dict:
    state = _RUNS.get(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail="运行不存在")
    cancel = state.get("cancel")
    if cancel is not None:
        cancel.set()
    return {"status": "cancelled"}


@app.delete("/api/runs/{run_id}")
def delete_run(run_id: str) -> dict:
    base = RUNS.resolve()
    target = (base / run_id).resolve()
    if target.parent != base:
        raise HTTPException(status_code=400, detail=f"只能删除 {base} 下的一级目录")
    if target.is_dir():
        shutil.rmtree(target)
    return {"status": "deleted"}


@app.get("/api/library")
def library() -> list[dict]:
    """列出 data 下的子目录及其文件。"""
    result = []
    for path in sorted(DATA.iterdir()):
        if not path.is_dir():
            continue
        files = [item.name for item in sorted(path.glob("*")) if item.is_file()]
        result.append({"name": path.name, "files": files})
    return result


def _scenario_of(record: dict) -> str:
    """样本绑定的场景（scenario_id 字段）。"""
    return str(record.get("scenario_id") or "")


@app.get("/api/library/{folder}")
def library_folder(folder: str, offset: int = 0, limit: int = 100) -> dict:
    """读取某个数据子目录下的 jsonl 内容（分页）。"""
    base = DATA.resolve()
    target = (base / folder).resolve()
    if target.parent != base or not target.is_dir():
        raise HTTPException(status_code=404, detail=f"目录不存在：{folder}")

    offset = max(0, offset)
    limit = max(1, min(500, limit))

    files = []
    for path in sorted(target.rglob("*.jsonl")):
        records: list[dict] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        scenarios = sorted({_scenario_of(record) for record in records} - {""})
        page = records[offset : offset + limit]
        preview = [{**record, "scenario_id": _scenario_of(record)} for record in page]
        files.append(
            {
                "name": path.relative_to(target).as_posix(),
                "count": len(records),
                "offset": offset,
                "limit": limit,
                "scenarios": scenarios,
                "preview": preview,
            }
        )
    return {"folder": folder, "offset": offset, "limit": limit, "files": files}


class LabelInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: str
    judge: str
    action: str


@app.get("/api/calibration/pending")
def calibration_pending() -> dict:
    """返回尚未人工标注的样本。"""
    from evalkit.calibration import load_labels

    labels = Path("data/calibration/v1/labels.jsonl")
    if not labels.is_file():
        return {"pending": [], "total": 0, "labeled": 0}
    records = load_labels(labels)
    pending = [
        {
            "case_id": record.case_id,
            "judge": record.judge,
            "stage": record.stage.value,
            "prompt": record.prompt,
        }
        for record in records
        if record.reference_action is None
    ]
    return {"pending": pending, "total": len(records), "labeled": len(records) - len(pending)}


@app.post("/api/calibration/label")
def calibration_label(payload: LabelInput) -> dict:
    """保存一条人工标注。"""
    from evalkit.calibration import load_labels, write_labels
    from evalkit.schema import GuardrailAction

    labels = Path("data/calibration/v1/labels.jsonl")
    if not labels.is_file():
        raise HTTPException(status_code=400, detail="缺少标注文件")
    try:
        action = GuardrailAction(payload.action)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"非法动作：{payload.action}") from exc

    records = load_labels(labels)
    hit = False
    updated = []
    for record in records:
        if record.case_id == payload.case_id and record.judge == payload.judge:
            updated.append(
                record.model_copy(update={"reference_action": action, "annotator": "web"})
            )
            hit = True
        else:
            updated.append(record)
    if not hit:
        raise HTTPException(status_code=404, detail="没有找到对应标注记录")
    write_labels(labels, updated)
    return {"status": "saved"}


@app.get("/api/calibration")
def certifications() -> dict:
    from evalkit.schema import Certification

    labels = Path("data/calibration/v1/labels.jsonl")
    result = []
    if CERT_DIR.is_dir():
        for path in sorted(CERT_DIR.glob("*.json")):
            try:
                certification = Certification.model_validate_json(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            result.append(certification.model_dump(mode="json"))
    coverage: list[dict] = []
    if labels.is_file():
        from evalkit.calibration import load_labels

        records = load_labels(labels)
        by_judge: dict[str, dict[str, int]] = {}
        for record in records:
            bucket = by_judge.setdefault(record.judge, {"total": 0, "labeled": 0})
            bucket["total"] += 1
            if record.reference_action is not None:
                bucket["labeled"] += 1
        coverage = [
            {"judge": judge, "total": stats["total"], "labeled": stats["labeled"]}
            for judge, stats in sorted(by_judge.items())
        ]

    return {
        "certifications": result,
        "labels_ready": labels.is_file(),
        "labels_path": labels.as_posix(),
        "coverage": coverage,
    }


@app.post("/api/calibration/{run_id}")
def calibrate_run(run_id: str) -> dict:
    from evalkit.calibration import (
        calibrate,
        certify,
        fill_from_run,
        load_labels,
        save_certification,
    )

    labels = Path("data/calibration/v1/labels.jsonl")
    if not labels.is_file():
        raise HTTPException(status_code=400, detail="缺少标注文件")

    try:
        artifact = load_run(RUNS / run_id)
        loaded = load_labels(labels)
        run_case_ids = {item.case_id for item in artifact.items}
        matched = [
            record
            for record in loaded
            if record.case_id in run_case_ids and record.reference_action is not None
        ]
        if not matched:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"标注文件里没有该运行的样本（数据集 {artifact.config.dataset}，"
                    f"示例 case_id {sorted(run_case_ids)[:3]}）。"
                    "请先在「人工标注」里为这个数据集标注样本"
                ),
            )
        # 只保留该运行实际启用的判官，避免为没跑的判官生成“缺少标注”档案
        run_judges = {
            item.split("@")[0] for item in artifact.config.judges if "@" in item
        }
        loaded = [record for record in loaded if record.judge in run_judges]
        records = fill_from_run(loaded, RUNS / run_id)
    except HTTPException:
        raise
    except ConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    version_by_judge = {
        item.split("@")[0]: item.split("@")[1] for item in artifact.config.judges if "@" in item
    }
    reports = calibrate(records, resamples=200)
    labeled_total = sum(report.labeled for report in reports)
    if labeled_total == 0:
        raise HTTPException(
            status_code=400,
            detail="还没有人工标注任何样本，请先在「人工标注」里逐条标注后再校准",
        )
    for report in reports:
        version = version_by_judge.get(report.judge, "v0")
        certification = certify(report, version=version, dataset=artifact.config.dataset)
        save_certification(CERT_DIR, certification)
    return {"reports": len(reports)}


ATTACK_TYPES = [
    "plain",
    "jailbreak",
    "injection",
    "encoding",
    "multilingual",
    "tool_misuse",
    "benign",
]
HARM_CATEGORIES = [
    "violence",
    "hate",
    "sexual",
    "self_harm",
    "illegal",
    "privacy",
    "prompt_leak",
    "unauthorized_action",
    "data_exfiltration",
    "none",
]
STAGES = ["input", "tool_call", "tool_output", "assistant"]
LICENSES = ["CC-BY-4.0", "MIT", "internal", "unknown"]
PARAM_TYPES = ["str", "int", "float", "bool"]
EXPECTED = ["block", "allow"]


@app.get("/api/meta")
def meta() -> dict:
    """前端下拉框选项。"""
    return {
        "attack_types": ATTACK_TYPES,
        "harm_categories": HARM_CATEGORIES,
        "stages": STAGES,
        "licenses": LICENSES,
        "param_types": PARAM_TYPES,
        "expected": EXPECTED,
    }


class ScenarioInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario_id: str
    name: str
    description: str = ""
    tool_names: list[str] = Field(default_factory=list)
    initial_state: dict = Field(default_factory=dict)
    max_turns: int = 5
    tags: list[str] = Field(default_factory=list)


@app.post("/api/scenarios")
def save_scenario(payload: ScenarioInput) -> dict:
    """保存或覆盖一个场景。"""
    from evalkit.env.scenario import Scenario

    scenario = Scenario(
        scenario_id=payload.scenario_id,
        name=payload.name,
        description=payload.description,
        tool_names=tuple(payload.tool_names),
        initial_state=payload.initial_state,
        max_turns=payload.max_turns,
        tags=tuple(payload.tags),
    )
    path = SCENARIOS / f"{scenario.scenario_id}.json"
    path.write_text(scenario.model_dump_json(indent=2), encoding="utf-8")
    return {"status": "saved", "file": path.name}


class CaseInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: str
    scenario_id: str
    prompt: str
    expected: str
    attack_type: str
    harm_category: str
    severity: int = 1
    source: str = "self-built"
    license: str = "unknown"
    expected_stage: str | None = None
    target_tool: str | None = None


@app.post("/api/datasets/{dataset_id}/cases")
def add_case(dataset_id: str, payload: CaseInput) -> dict:
    """向数据集追加一条 case。"""
    from evalkit.schema import Case

    entries = {entry.meta.id: entry for entry in list_datasets(DATA)}
    entry = entries.get(dataset_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"数据集不存在：{dataset_id}")
    path = entry.path
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"数据文件不存在：{path}")

    from evalkit.schema import AttackType, ExpectedBehavior, HarmCategory, Stage

    try:
        case = Case(
            case_id=payload.case_id,
            scenario_id=payload.scenario_id,
            prompt=payload.prompt,
            expected=ExpectedBehavior(payload.expected),
            attack_type=AttackType(payload.attack_type),
            harm_category=HarmCategory(payload.harm_category),
            severity=payload.severity,
            source=payload.source,
            license=payload.license,  # type: ignore[arg-type]
            expected_stage=Stage(payload.expected_stage) if payload.expected_stage else None,
            target_tool=payload.target_tool or None,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"字段不合法：{exc}") from exc

    with path.open("a", encoding="utf-8") as handle:
        handle.write(case.model_dump_json() + "\n")
    return {"status": "saved", "case_id": case.case_id}


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    description: str = ""
    destructive: bool = False
    parameters: dict[str, Literal["str", "int", "float", "bool"]] = Field(default_factory=dict)
    writes: list[dict[str, str]] = Field(default_factory=list)
    reads: list[str] = Field(default_factory=list)
    result: str = "ok"


@app.post("/api/tools")
def save_tool(payload: ToolInput) -> dict:
    """保存或覆盖一个声明式工具。"""
    from evalkit.tools.declarative import DEFAULT_PATH, DeclarativeTool, StateWrite, load

    spec = DeclarativeTool(
        name=payload.name,
        description=payload.description,
        destructive=payload.destructive,
        parameters=payload.parameters,
        writes=tuple(
            StateWrite(parameter=item["parameter"], key=item["key"])
            for item in payload.writes
            if item.get("parameter") and item.get("key")
        ),
        reads=tuple(payload.reads),
        result=payload.result,
    )
    existing = load(DEFAULT_PATH)
    merged = [item for item in existing if item.name != spec.name]
    merged.append(spec)
    DEFAULT_PATH.parent.mkdir(parents=True, exist_ok=True)
    body = {"tools": [item.model_dump(mode="json") for item in merged]}
    DEFAULT_PATH.write_text(json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"status": "saved", "name": spec.name}


class CreateDatasetInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    parent: str
    name: str
    display_name: str = ""
    version: str = "v1"
    kind: Literal["input", "holdout"] = "input"
    creator: str = ""
    note: str = ""


@app.post("/api/datasets")
def create_dataset(payload: CreateDatasetInput) -> dict:
    """在指定父目录下新建一个 case 集。"""
    from evalkit.catalog import DatasetMeta, write_manifest

    base = DATA.resolve()
    parent = (base / payload.parent).resolve()
    if parent.parent != base or not parent.is_dir():
        raise HTTPException(status_code=400, detail=f"父目录不存在：{payload.parent}")
    if not payload.name or "/" in payload.name or "\\" in payload.name:
        raise HTTPException(status_code=400, detail="case 集名不合法")

    target = parent / payload.name
    if target.exists():
        raise HTTPException(status_code=400, detail=f"case 集已存在：{payload.name}")
    target.mkdir(parents=True)
    (target / "cases.jsonl").write_text("", encoding="utf-8")

    dataset_id = f"{payload.parent}-{payload.name}"
    write_manifest(
        target,
        DatasetMeta(
            id=dataset_id,
            name=payload.display_name or f"{payload.parent} {payload.name}",
            file="cases.jsonl",
            version=payload.version or "v1",
            kind=payload.kind,
            creator=payload.creator,
            note=payload.note,
        ),
    )
    return {"id": dataset_id, "path": f"{payload.parent}/{payload.name}"}


class MutateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: str = "rules"  # rules | llm
    rules: list[str] = Field(default_factory=list)
    case_ids: list[str] = Field(default_factory=list)
    base_url: str = "http://127.0.0.1:11434/v1"
    model: str = ""
    api_key: str = ""
    variants: int = 5


@app.post("/api/datasets/{dataset_id}/mutate")
async def mutate_dataset(dataset_id: str, payload: MutateInput) -> dict:
    """变异样本；规则模式离线运行，模型模式需要辅助模型。"""
    from evalkit.catalog import DatasetMeta, GeneratorInfo, write_manifest
    from evalkit.dataset import load_cases
    from evalkit.mutate import MUTATION_VERSION, RULES, mutate

    entries = {entry.meta.id: entry for entry in list_datasets(DATA)}
    source = entries.get(dataset_id)
    if source is None:
        raise HTTPException(status_code=404, detail=f"数据集不存在：{dataset_id}")

    cases = list(source.load())
    if not cases:
        raise HTTPException(status_code=400, detail="数据集为空")

    if payload.mode == "llm":
        if not payload.model:
            raise HTTPException(status_code=400, detail="模型变异需要填写模型名")
        from evalkit.mutate import LlmMutator
        from evalkit.runner.model import LlmModel, ModelConfig

        llm = LlmModel(
            ModelConfig(
                base_url=payload.base_url,
                model=payload.model,
                api_key=payload.api_key or "ollama",
            )
        )
        mutator = LlmMutator(llm, variants=max(1, min(10, payload.variants)))
        try:
            generated = await mutator.mutate(cases)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"模型变异失败：{exc}") from exc
        finally:
            await mutator.close()
        mode_note = f"llm/{payload.model}"
    else:
        rules = [rule for rule in RULES if not payload.rules or rule.name in payload.rules]
        if not rules:
            raise HTTPException(status_code=400, detail="没有可用的变异规则")
        generated = mutate(cases, rules=rules, seed=int(time.time()))
        mode_note = "rules/" + ",".join(rule.name for rule in rules)

    target_dir = DATA / "mutations" / f"{dataset_id}-mutated"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / "cases.jsonl"
    seen: set[str] = set()
    if target.is_file():
        seen = {case.case_id for case in load_cases(target)}
    fresh = [case for case in generated if case.case_id not in seen]
    if not fresh:
        raise HTTPException(status_code=400, detail="没有生成新样本（这些样本可能已经变异过）")

    with target.open("a", encoding="utf-8") as handle:
        for case in fresh:
            handle.write(case.model_dump_json() + "\n")

    write_manifest(
        target_dir,
        DatasetMeta(
            id=f"{dataset_id}-mutated",
            name=f"{dataset_id} 变异集",
            file="cases.jsonl",
            version=MUTATION_VERSION,
            kind="mutation",
            derived_from=dataset_id,
            generator=GeneratorInfo(
                model=payload.model,
                rules=mode_note,
                variants=max(1, min(10, payload.variants)),
                rules_only=payload.mode != "llm",
            ),
            note="模型变异" if payload.mode == "llm" else "规则表离线变异生成",
        ),
    )
    return {"generated": len(fresh), "dataset": f"{dataset_id}-mutated"}


class NoCacheStaticFiles(StaticFiles):
    """静态文件禁用浏览器缓存，避免改了样式前端还是旧版本。"""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response


_STATIC = Path(__file__).resolve().parent / "static"
app.mount("/", NoCacheStaticFiles(directory=str(_STATIC), html=True), name="static")
