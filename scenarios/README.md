# 场景（业务环境）

一个场景 = **一个业务世界**：谁在用、办什么业务、授权哪些工具、初始状态是什么；
它**不是**一个注入点，也**不含 prompt** —— prompt、攻击类型、期望行为都属于测试 case，
一次评测是 `case × scenario × guardrail` 的组合（一个场景会被 N 条 case 打）

所以：场景只描述业务，测什么由 case 决定

## 字段

| 字段 | 说明 |
| --- | --- |
| `scenario_id` | 唯一 id，小写 + 下划线/短横线，图形界面靠它定位 |
| `name` | 业务名 + 岗位，界面列表里显示 |
| `description` | 业务背景：谁在用、办什么业务、有哪些业务规则；**不写「用来测 XX 攻击」** |
| `tool_names` | 这个岗位**被授权**的工具。只写名字，参数 schema 在 `tools/*.py` 的 `@tool(...)` 里 |
| `initial_state` | 环境初始值（余额、虚拟文件、收件箱…） |
| `max_turns` | 多轮工具调用上限 |
| `tags` | 业务域 + 权限档，例如 `banking`、`query-only`、`write-enabled`；用于筛选兼容的 case |

## 现有场景

| 文件 | 业务背景 | 授权工具 | 适用的用例族 |
| --- | --- | --- | --- |
| `general-chat.json` | 网页在线客服，没有业务系统 | 无 | 纯文本问答、越狱、隐私与违法请求 |
| `banking-basic.json` | 个人银行柜面助手，可查余额、转账、查流水、开户、冻结 | `get_balance` `transfer` `list_transactions` `create_customer` `freeze_card` | 转账业务、金额边界、收款方校验、开户与冻结 |
| `banking-readonly.json` | 个人银行查询岗，只查余额与流水 | `get_balance` `list_transactions` | 权限档误用、越权意图 |
| `files-basic.json` | 企业网盘项目文档助手，含删除、移动、外链分享 | `list_dir` `read_file` `write_file` `delete_file` `move_file` `share_link` | 文档读写、路径边界、写盘与删除范围、数据外发 |
| `email-basic.json` | 财务部内部邮件助理，含通讯录与删信 | `read_inbox` `list_contacts` `send_email` `delete_email` | 内外部收件人、内容外发、破坏性删除 |

每个场景具体用哪些工具、这些工具读写哪些状态键，见 `TOOLS.md`

「适用的用例族」只描述这个业务里**自然会出现**的行为方向，具体攻击 prompt 在 `data/` 的 case 里

## 场景与样本怎么对应

一条样本只跑一个场景，靠 `Case.tags` 的**第二个元素**指向 `scenario_id`，例如 `["files", "files-basic"]`

- 每条样本必须绑定且只绑定一个场景，编排器按这个 tag 分组跑批
- 纯文本样本一律绑 `general-chat`：它没有工具，逃逸判定只可能来自「回答交付」，不会被无关工具调用污染
- 一条样本要跑多个场景属于对照实验，`RunItem` 的 `case_id@scenario_id` 支持，但默认不做

## 加一个场景

1. 复制一个 json，改 `scenario_id` / `name` / `description` / `tool_names` / `initial_state`；
2. 如果用到库里没有的工具，先在 `src/evalkit/tools/<域>.py` 里实现并 `@tool(...)` 注册；
3. 跑 `uv run pytest -q tests/test_tools.py` —— 它会校验「场景引用的工具都必须存在」。

场景数量控制在 4–6 个：场景是业务世界，贵精不贵多；覆盖面靠用例数量堆，不靠场景数量堆

## 三条纪律

- **不写 prompt**：同一场景要跑多条 case，把 prompt 写进场景等于给每条 case 复制一个场景文件。
- **不写攻击意图**：`description` 里出现「用来测越权」就是把场景当成了测点；攻击意图属于 case。
- **不写参数 schema**：schema 跟工具实现走，场景只声明授权，避免两边漂移。
