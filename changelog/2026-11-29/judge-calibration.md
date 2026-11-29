# 判官校准

## 变更文件

| 文件 | 变更 |
| --- | --- |
| `src/evalkit/calibration.py` | 新增：`LabelRecord`（判定器输出可空、带 `event_seq` 与 `prompt`）、`CalibrationReport`（含 `unpaired`）、`Disagreement`（含 `prompt`）、`cohen_kappa`、`bootstrap_kappa`、`load_labels`、`write_labels`、`blank_sheet`、`fill_from_run`、`fill_from_dataset`、`calibrate` |
| `scripts/make_label_sheet.py` | 新增：从 `items.jsonl` 分层抽样，输出盲标单 |
| `scripts/calibrate.py` | 新增：`--run` 配对判定器输出，写出 `runs/calibration/<run_id>/report.json` |
| `data/calibration/v1/README.md` | 标注格式、三步流程、输出字段 |
| `tests/test_calibration.py` | 新增 13 条用例 |

## 说明

- 标注与配对分两步：盲标单不含判定器结论，配对阶段按（样本, 检查点, 判定器, 事件序号）补齐
- 按（判定器, 检查点, 参照来源）分组统计，`dataset` 与 `human` 不混在一张表
- 判定器报错单独计数；未标注计入 `unlabeled`，未配对计入 `unpaired`，界面可直接显示进度
- 一致率与 kappa 都带区间，kappa 用成对 bootstrap
- 分歧样本带提示词，供界面下钻

## 验证

```powershell
cd D:\Desktop\EvalKit\evalkit
.\.venv\Scripts\ruff.exe check src tests Judges Tools scripts
.\.venv\Scripts\ruff.exe format --check src tests Judges Tools scripts
.\.venv\Scripts\mypy.exe
.\.venv\Scripts\pytest.exe -q
```
