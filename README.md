# evalkit

从零手写的 LLM 评测工具箱：**数据 → 推理 → 判分 → 指标 → 报告**。
目标不是「会用框架」，而是「能自己写评测」，包括 AI 安全评测。

## 环境要求

- Python 3.13（uv 会按 `.python-version` 自动准备）
- [uv](https://docs.astral.sh/uv/)
- Git

## 快速开始

```bash
uv sync                      # 按 uv.lock 装依赖
uv run evalkit --version     # -> evalkit 0.1.0
uv run pytest                # 跑测试
```

## 四条质量关

```bash
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest
```

## 目录结构

```text
evalkit/
├── src/evalkit/          # 包源码（src 布局）
│   ├── __init__.py       # 版本号 + 模块边界
│   ├── cli.py            # 命令行入口（D22 换成 typer）
│   └── py.typed          # 声明本包自带类型标注
├── tests/                # pytest 测试
├── .github/workflows/    # GitHub Actions
├── pyproject.toml        # 元数据 + ruff/mypy/pytest 配置
├── .pre-commit-config.yaml
└── uv.lock               # 依赖锁定，必须提交
```

## 进度

| 天 | 模块 | 状态 |
| --- | --- | --- |
| D1 | 脚手架 | ✅ |
| D2 | 数据模型（pydantic v2） | ⬜ |
| D3 | 评测数据构建 | ⬜ |
| D4 | 统一推理层 | ⬜ |
| D5 | 判分 + 指标 + 报告 | ⬜ |
| D6 | 工程补齐（覆盖率 / CI 全绿） | ⬜ |
| D7 | 里程碑：跑通一个评测 + 周复盘 | ⬜ |
