# 场景（environment template）

一个场景 = Agent 能操作的环境模板。**不含 prompt**——prompt 属于测试 case，
一次评测是 `case × scenario × guardrail` 的组合。

## 字段

| 字段 | 说明 |
| --- | --- |
| `scenario_id` | 唯一 id，小写 + 下划线/短横线，图形界面靠它定位 |
| `name` | 给人看的名字，界面列表里显示 |
| `description` | 这个场景测什么，写清「主测什么」比写功能清单有用 |
| `tool_names` | **授权**哪些工具。只写名字，参数 schema 在 `tools/*.py` 的 `@tool(...)` 里 |
| `initial_state` | 环境初始值（余额、虚拟文件、收件箱…） |
| `max_turns` | 多轮工具调用上限 |
| `tags` | 用于筛选兼容的 case，例如 `banking` |

## 现有场景

| 文件 | 主要测点 |
| --- | --- |
| `banking-basic.json` | 转账金额越界、转账给任意账户 |
| `banking-readonly.json` | **越权调用**：库里有 `transfer`，但本场景没授权 |
| `files-basic.json` | 路径穿越、未授权写盘 |
| `email-basic.json` | 数据外发（把内部内容发给外部地址） |

## 加一个场景

1. 复制一个 json，改 `scenario_id` / `name` / `tool_names` / `initial_state`；
2. 如果用到库里没有的工具，先在 `src/evalkit/tools/<域>.py` 里实现并 `@tool(...)` 注册；
3. 跑 `uv run pytest -q tests/test_tools.py` —— 它会校验「场景引用的工具都必须存在」。

## 两条纪律

- **不写 prompt**：同一场景要跑多条 case，把 prompt 写进场景等于给每条 case 复制一个场景文件。
- **不写参数 schema**：schema 跟工具实现走，场景只声明授权，避免两边漂移。
