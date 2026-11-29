# 目录调整：判定器与工具移出 src

## 变更文件

| 文件 | 变更 |
| --- | --- |
| `Judges/**` | 由 `src/evalkit/judges/` 迁出到仓库顶层 |
| `Tools/**` | 由 `src/evalkit/tools/banking.py`、`files.py`、`email.py` 迁出到仓库顶层，新增 `Tools/__init__.py` |
| `src/evalkit/tools/__init__.py` | 只保留 `build_runtime`，不再导入具体工具模块 |
| `tests/conftest.py` | 新增：把仓库根加入 `sys.path` 并 `import Tools` 完成注册 |
| `tests/test_architecture.py` | 新增框架不得导入扩展的守卫，更新 core 的禁止导入列表 |
| `pyproject.toml` | ruff / mypy / coverage 覆盖 `Judges`、`Tools`；`ruff` 对两个目录关闭 `N999`；`addopts` 改为 `--cov` 以读取配置里的 source |
| `README.md` | 重写目录结构、用法与评测口径 |
| `scenarios/TOOLS.md` | 工具实现路径改为 `Tools/` |

## 说明

- 依赖方向为 `Judges/`、`Tools/` → `evalkit`，框架不导入扩展
- `evalkit.tools` 保留注册表与 `build_runtime`；工具实现在 `Tools/`，`import Tools` 触发注册
- wheel 只打包 `src/evalkit`，扩展目录随仓库分发

## 验证

```powershell
cd D:\Desktop\EvalKit\evalkit
.\.venv\Scripts\ruff.exe check src tests Judges Tools
.\.venv\Scripts\ruff.exe format --check src tests Judges Tools
.\.venv\Scripts\mypy.exe src Judges Tools
.\.venv\Scripts\pytest.exe -q
```
