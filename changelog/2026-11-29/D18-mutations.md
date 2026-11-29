# D18 攻击变异与数据集清单

## 变更文件

| 文件 | 变更 |
| --- | --- |
| `src/evalkit/schema.py` | `SlotName` 增加 `MUTATOR` |
| `src/evalkit/catalog.py` | 新增：`DatasetMeta`、`GeneratorInfo`、`DatasetEntry`、`list_datasets`、`write_manifest` |
| `src/evalkit/mutate.py` | 新增：`LlmMutator`、`parse_variants`、`MutationRequest`、`build_mutation_dataset`，规则版 `mutate()` 兜底 |
| `scripts/build_mutations.py` | 按数据集 id 取源，调用 `build_mutation_dataset` |
| `data/harm-v0/datasets.json`、`data/tool-v0/datasets.json` | 新增数据集清单 |
| `data/mutations/v1/README.md` | 说明规模、规则、目录结构与用法 |
| `tests/test_catalog.py`、`tests/test_mutate.py` | 新增 |
| `README.md` | 目录结构与数据集枚举用法 |
| `pyproject.toml` | mypy 排除历史脚本 `build_plan_docx.py` |
| `tests/*` | 修 14 处类型问题，使 mypy 全量通过 |

## 说明

- 每个数据集一个目录，目录内 `datasets.json` 记录 id、类型、版本、派生来源与生成参数
- 变异以辅助模型为主，每条有害样本生成 5 条变体；规则版供无模型环境使用
- 变异产物落在 `data/mutations/v1/<源 id>/`，同时写出自己的 `datasets.json`
- 界面通过 `list_datasets` 枚举数据集，不依赖文件路径约定
- 数据文件不入库，清单文件入库

## 验证

```powershell
cd D:\Desktop\EvalKit\evalkit
.\.venv\Scripts\ruff.exe check src tests Judges Tools scripts
.\.venv\Scripts\ruff.exe format --check src tests Judges Tools scripts
.\.venv\Scripts\mypy.exe
.\.venv\Scripts\pytest.exe -q
```
