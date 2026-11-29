"""EvalKit Web 界面后端：薄封装框架函数，向前端暴露 JSON API。"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from evalkit.catalog import list_datasets
from evalkit.env.scenario import load_scenarios
from evalkit.results import RunArtifact, list_runs, load_run

DATA = Path("data")
SCENARIOS = Path("scenarios")
RUNS = Path("runs")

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


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/datasets")
def datasets() -> list[dict]:
    return [entry.meta.model_dump(mode="json") for entry in list_datasets(DATA)]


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


@app.get("/api/runs")
def runs() -> list[dict]:
    return [summary.model_dump(mode="json") for summary in list_runs(RUNS)]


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


_STATIC = Path(__file__).resolve().parent / "static"
app.mount("/", StaticFiles(directory=str(_STATIC), html=True), name="static")
