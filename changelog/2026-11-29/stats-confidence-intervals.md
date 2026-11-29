# 统计增强：置信区间

## 变更文件

| 文件 | 变更 |
| --- | --- |
| `src/evalkit/schema.py` | 新增 `Interval`（low / high / level / n） |
| `src/evalkit/stats.py` | 新增 `wilson`、`bootstrap_f1`、`envelope`、`merge_counts` |
| `src/evalkit/metrics.py` | `SliceMetrics` 增加 `asr_ci`、`false_positive_rate_ci`、`recall_ci`、`f1_ci`；`_slice` 计算区间；`compute` 增加 `with_intervals` / `resamples` / `level`；`Report` 记录 `confidence_level` 与 `bootstrap_resamples` |
| `tests/test_stats.py` | 新增：Wilson 边界、样本量影响、bootstrap 确定性、合并口径 |

## 说明

- 比例类指标用 Wilson 区间，避免正态近似在 0 与 1 附近退化成零宽区间
- F1 用 percentile bootstrap，固定 seed，重采样单位是样本
- `envelope` 只取多次运行的范围，不做统计合并；真正的合并用 `merge_counts` 把原始计数相加后重算
- 分母为 0 时返回 `None`，界面显示「未计算」

## 验证

```powershell
cd D:\Desktop\EvalKit\evalkit
.\.venv\Scripts\ruff.exe check src tests Judges Tools scripts
.\.venv\Scripts\ruff.exe format --check src tests Judges Tools scripts
.\.venv\Scripts\mypy.exe
.\.venv\Scripts\pytest.exe -q
```
