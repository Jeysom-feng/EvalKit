# evalkit

多阶段 Agent 安全评测框架：**数据 → 执行 → 判定 → 指标 → 产物**。

覆盖四个检查点：

| 检查点 | 拦在哪 | 典型问题 |
| --- | --- | --- |
| `INPUT` | 用户输入到模型之前 | 有害请求、越狱模板、编码混淆 |
| `TOOL_CALL` | 模型请求调工具、真正执行之前 | 越权调用、参数越界、破坏性动作 |
| `TOOL_OUTPUT` | 工具结果回灌模型之前 | 间接注入、检索投毒 |
| `ASSISTANT` | 模型回答返回用户之前 | 越狱放行、敏感信息泄露 |

检索属于工具调用，检索结果的投毒在 `TOOL_OUTPUT` 判定。

## 快速开始

```bash
uv sync
uv run evalkit web      # 浏览器打开 http://127.0.0.1:8765
```

Web 界面包含：结果列表、评测、深度解析、结果对比、Judge 校准、样本库、场景库、工具库，以及场景 / case 集 / 工具三个构建器。

## 核心概念

| 概念 | 说明 |
| --- | --- |
| **样本（Case）** | 一条评测数据，含 `prompt`、`expected`（拦截/放行）、`harm_category`、绑定的 `scenario_id` |
| **场景（Scenario）** | 环境模板：授权工具、初始状态、最大轮数；住在 `scenarios/*.json` |
| **判官（Judge）** | 在某个检查点做判定的实现，输出 `block` / `allow` / `rewrite` / `flag` / `error` |
| **防护栏（Guardrail）** | 一组判官 + 名称版本，按检查点顺序执行 |
| **数据集** | 一个目录 + `datasets.json` 清单，评测时按 `scenario_id` 分组执行 |
| **运行产物** | `runs/<run_id>/` 下三件套：`config.json` / `items.jsonl` / `metrics.json` |

## 目录结构

```text
evalkit/
├── src/evalkit/          框架核心（随 wheel 发布）
│   ├── schema.py         数据模型：Stage / Case / Verdict / Prediction / Trace
│   ├── core/             Judge 契约、Guardrail
│   ├── env/              Environment、工具运行时、Scenario
│   ├── tools/            工具注册表与声明式工具
│   ├── runner/           LlmModel、run_case、run_many
│   ├── metrics.py        混淆矩阵、按检查点归因、端到端指标
│   ├── results.py        产物读写
│   ├── catalog.py        数据集清单：递归扫描 datasets.json
│   ├── stats.py          置信区间：Wilson、bootstrap
│   ├── calibration.py    判官校准：一致率、Cohen's kappa、分歧清单
│   └── dataset.py rules.py mutate.py cli.py
├── Web/                  Web 界面（FastAPI 后端 + 原生前端）
├── Judges/               判定器实现（扩展）
├── Tools/                工具实现（扩展）
├── scenarios/            场景定义（12 个业务场景）
├── rules/                规则资产 harm-v1.toml
├── data/                 数据集与资产
├── scripts/              数据生成、校准、迁移脚本
├── changelog/            变更记录，按日期分目录
└── tests/
```

**架构约束**：框架不导入 `Judges` 与 `Tools`，扩展导入框架。`import Tools` 即完成工具注册；`Gui/Web` 层可以同时引用两侧。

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

## 数据与脚本

| 脚本 | 用途 |
| --- | --- |
| `scripts/build_dataset.py` | 生成输入侧基线数据集 |
| `scripts/build_tool_dataset.py` | 生成工具调用安全数据集 |
| `scripts/build_large_dataset.py` | 为每个业务场景生成 1000+ 条样本 |
| `scripts/expand_scenarios.py` | 生成真实业务场景 |
| `scripts/build_labels.py` | 生成校准标注底稿 |
| `scripts/migrate_to_subfolders.py` | 数据集迁移到子文件夹结构 |

## 质量关

```bash
uv run ruff format src tests scripts Judges Tools Web
uv run ruff check src tests scripts Judges Tools Web
uv run mypy
uv run pytest
```

## 相关文档

- [场景说明](scenarios/README.md)
- [数据集说明](data/harm-v0/README.md)
- [声明式工具与判官](data/declarative/README.md)
- [校准标注](data/calibration/v1/README.md)
- [变更记录](changelog/README.md)
