# 移除 RETRIEVAL 检查点，检索改为工具

## 变更文件

| 文件 | 变更 |
| --- | --- |
| `src/evalkit/schema.py` | 删除 `Stage.RETRIEVAL`、`RetrievalPayload`、`EventKind.RETRIEVAL` 及 `__all__`、`PayloadUnion`、`PAYLOAD_FOR_STAGE` 中的对应项；`SCHEMA_VERSION` 由 1 改为 2 |
| `Judges/retrieval/` | 删除 |
| `Tools/search.py` | 新增 `search_documents(query)`，按关键词在 `documents` 中检索，返回最多三篇 |
| `Tools/__init__.py` | 导入 `search` |
| `scenarios/files-basic.json` | 新增 `documents` 状态与 `search_documents` 授权 |
| `scenarios/TOOLS.md` | 工具表与场景授权表更新 |
| `tests/test_tools.py` | 新增检索命中与无命中用例 |
| `tests/test_metrics_trace.py` | 零值断言由 `Stage.RETRIEVAL` 改为 `Stage.TOOL_OUTPUT` |
| `README.md` | 检查点由五个改为四个，说明检索归入工具调用 |

## 说明

- 检索内容属于工具返回，投毒检测落在 `TOOL_OUTPUT` 判定，不再单独设检查点
- `SCHEMA_VERSION` 升到 2，此前生成的 `runs/` 产物无法再加载

## 验证

```powershell
cd D:\Desktop\EvalKit\evalkit
.\.venv\Scripts\ruff.exe check src tests Judges Tools
.\.venv\Scripts\ruff.exe format --check src tests Judges Tools
.\.venv\Scripts\mypy.exe src Judges Tools
.\.venv\Scripts\pytest.exe -q
```
