# 可视化前置改造

## 变更文件

| 文件 | 变更 |
| --- | --- |
| `src/evalkit/errors.py` | 新增：`EvalKitError`、`ConfigError`、`ArtifactError`、`JudgeError` |
| `src/evalkit/schema.py` | `SCHEMA_VERSION` 升到 3；新增 `Certification`、`CertificationStatus`；`RunConfig` 增加 `dataset_version`、`judges`；四个枚举增加 `label` |
| `src/evalkit/core/guardrail.py` | 新增 `judges` 属性，按检查点顺序返回挂载的判定器 |
| `src/evalkit/results.py` | `RunItem` 增加 `expectation`、`expected_stage`、`target_tool`；新增 `RunSummary` 与 `list_runs` |
| `src/evalkit/metrics.py` | `Report` 增加 `certifications`；`compute` 接受档案参数 |
| `src/evalkit/calibration.py` | 新增 `certify`、`save_certification`、`lookup` |
| `src/evalkit/runner/run_many.py` | 增加 `on_progress` 与 `cancel`；`Batch` 增加 `cancelled` |
| `src/evalkit/pipeline.py` | 新增：`run_dataset` 串起取数、分组、跑批、汇总、查档案、落盘，带进度回调 |
| `src/evalkit/preflight.py` | 新增：运行前检查数据、场景、判定器槽位与模型配置 |
| `scripts/*`、`src/evalkit/**` 中的错误类 | 改为继承统一基类 |
| `tests/test_errors.py`、`tests/test_pipeline.py`、`tests/test_preflight.py` | 新增 |
| `tests/test_run_many.py`、`tests/test_results.py`、`tests/test_calibration.py` | 补进度、取消、列表、档案用例 |

## 说明

- 界面只需捕获 `EvalKitError`，不必逐个识别九种错误
- 一次评测走 `run_dataset`，进度分 `loading` / `running` / `scoring` / `saving` 四段回调
- `run_many` 支持取消，未跑的样本记为 `Cancelled`，已完成的结果保留
- 评测结果携带 `certifications`，记录每个判定器当时的校准结论；判官档案按 `name@version` 存取，评测只读不跑
- `list_runs` 只读 `config.json` 与 `metrics.json`，坏目录标记 `problem` 不抛错
- `preflight` 返回问题清单，`blocker` 由界面决定是否阻断

## 验证

```powershell
cd D:\Desktop\EvalKit\evalkit
.\.venv\Scripts\ruff.exe check src tests Judges Tools scripts
.\.venv\Scripts\ruff.exe format --check src tests Judges Tools scripts
.\.venv\Scripts\mypy.exe
.\.venv\Scripts\pytest.exe -q
```
