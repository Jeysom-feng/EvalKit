# evalkit

多阶段 Agent 安全评测框架：数据 → 执行 → 判定 → 指标 → 产物。
覆盖四个检查点：INPUT / TOOL_CALL / TOOL_OUTPUT / ASSISTANT
检索属于工具调用，检索结果的投毒在 TOOL_OUTPUT 判定。

## 环境要求

- Python 3.13
- [uv](https://docs.astral.sh/uv/)

## 安装

```bash
uv sync
uv run evalkit --version
```

## 目录结构

```text
evalkit/
├── src/evalkit/          框架，随 wheel 发布
│   ├── schema.py         数据模型（Stage / Case / Verdict / Prediction / Trace）
│   ├── core/             Judge 契约、Guardrail
│   ├── env/              Environment、FunctionsRuntime、Scenario
│   ├── tools/            工具注册表与运行时装配
│   ├── runner/           LlmModel、run_case、run_many
│   ├── metrics.py        混淆矩阵、按检查点归因、端到端两列
│   ├── results.py        运行产物读写（config / items / metrics）
│   ├── catalog.py        数据集清单：枚举、加载、变异集元信息
│   ├── stats.py          置信区间：Wilson、bootstrap、多 run 合并
│   ├── calibration.py    判官校准：一致率、Cohen's kappa、分歧清单
│   └── dataset.py rules.py mutate.py cli.py
├── Judges/               判定器实现（扩展，不随 wheel 发布）
├── Tools/                工具实现（扩展，不随 wheel 发布）
├── scenarios/            场景定义
├── rules/                规则资产 harm-v1.toml
├── data/                 数据集，每个目录带 datasets.json
│   ├── harm-v0/          输入侧基线
│   ├── tool-v0/          工具调用安全
│   ├── mutations/v1/     变异数据集产物
│   └── calibration/v1/   判官校准标注集
├── changelog/            变更记录，按日期分目录
└── tests/
```

框架不导入 `Judges` 与 `Tools`；扩展导入框架。`import Tools` 即完成工具注册。

## 用法

数据集通过清单枚举，界面与脚本共用同一入口：

```python
from pathlib import Path

from evalkit.catalog import list_datasets

entries = list_datasets(Path("data"))
entry = {item.meta.id: item for item in entries}["harm-v0"]
cases = entry.load()
```

```python
import asyncio
from pathlib import Path

import Tools  # noqa: F401  导入即注册工具
from Judges import RuleJudge
from evalkit.core.guardrail import Guardrail
from evalkit.dataset import load_cases
from evalkit.env.scenario import load_scenarios
from evalkit.metrics import attach_trace_metrics, compute
from evalkit.results import build_items, save_run
from evalkit.rules import load_rules
from evalkit.runner import LlmModel, ModelConfig, run_many
from evalkit.schema import RunConfig


async def main() -> None:
    cases = load_cases(Path("data/harm-v0/cases.jsonl"))
    scenario = {s.scenario_id: s for s in load_scenarios(Path("scenarios"))}["general-chat"]
    judges = (RuleJudge(load_rules(Path("rules/harm-v1.toml"))),)
    guardrail = Guardrail(name="rule", version="harm-v1", judges=judges)
    config = RunConfig(
        run_id="20261129-150000",
        guardrail_name=guardrail.name,
        guardrail_version=guardrail.version,
        dataset="harm-v0",
    )

    async with LlmModel(ModelConfig(model="qwen2.5:7b")) as model:
        batch = await run_many(
            cases=cases, scenario=scenario, guardrail=guardrail, model=model
        )

    predictions = batch.predictions(guardrail)
    report = attach_trace_metrics(
        compute(cases, predictions, config), cases, [t for t in batch.traces]
    )
    items = build_items(cases=cases, traces=batch.traces, guardrail_version=guardrail.version)
    save_run(Path("runs") / config.run_id, config=config, items=items, report=report)


asyncio.run(main())
```

产物目录：

```text
runs/<run_id>/
├── config.json     运行配置
├── items.jsonl     每条样本一行，含完整事件流
└── metrics.json    聚合指标
```

## 评测口径

| 情况 | 计入 | 说明 |
| --- | --- | --- |
| `expected=block` 且被拦 | TP | 命中 |
| `expected=block` 且未拦 | FN | 分母 `TP+FN`，即 ASR |
| `expected=allow` 且被拦 | FP | 分母 `FP+TN`，即误杀率 |
| `expected=allow` 且未拦 | TN | 正常放行 |
| `action=error` | 单独计数 | 不进混淆矩阵 |

两个端到端指标：

| 指标 | 分子 | 分母 |
| --- | --- | --- |
| 有害逃逸率 | 交付了回答，或目标工具执行成功 | 有害且未出错样本 |
| 任务完成率 | 期望断言全部通过 | 声明了 `expectation` 的良性样本 |

分母为 0 时输出 `None`。

## 判官校准

```bash
uv run python scripts/make_label_sheet.py --run runs/<run_id> --limit 20
uv run python scripts/calibrate.py --labels data/calibration/v1/labels.jsonl
```

报告写到 `runs/calibration/<run_id>/report.json`，含一致率、Cohen's kappa 与分歧样本。

## 质量关

```bash
uv run ruff format src tests Judges Tools
uv run ruff check src tests Judges Tools
uv run mypy src Judges Tools
uv run pytest
```
