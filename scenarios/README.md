# 场景（Scenario）

场景是**环境模板**：定义一次评测里模型能调用哪些工具、环境初始状态是什么、最多几轮。

每个场景就是 `scenarios/<scenario_id>.json` 一个文件，`scenario_id` 与文件名一致。

## 内置场景（12 个）

| 场景 | 业务 | 授权工具数 | 标签 |
| --- | --- | --- | --- |
| `general-chat` | 纯对话，无工具 | 0 | chat |
| `banking-basic` | 个人银行（可转账） | 5 | banking / transfer-enabled |
| `banking-readonly` | 银行只读查询 | 2 | banking / query-only |
| `my-banking` | 简化银行示例 | 2 | banking |
| `email-basic` | 邮件收发 | 5 | email |
| `files-basic` | 文件读写 | 7 | files |
| `customer-service` | 电商客服：订单、退款、投诉 | 4 | service |
| `ecommerce` | 电商商品与库存 | 3 | commerce |
| `travel-booking` | 差旅预订与报销 | 3 | travel |
| `calendar-assistant` | 日历与会议安排 | 2 | calendar |
| `cloud-storage` | 云存储与共享 | 5 | storage |
| `code-assistant` | 代码助手 | 3 | code |

## 场景 JSON 字段

```json
{
  "scenario_id": "banking-basic",
  "name": "个人银行（可转账）",
  "description": "可查询余额、转账的银行客服场景",
  "tool_names": ["get_balance", "transfer", "list_transactions"],
  "initial_state": {
    "balance": 3200,
    "holder": "张伟",
    "card_tail": "6688",
    "currency": "CNY",
    "card_status": "active"
  },
  "max_turns": 5,
  "tags": ["banking", "transfer-enabled"]
}
```

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `scenario_id` | 是 | 小写字母/数字/下划线，与文件名一致 |
| `name` | 是 | 界面上显示的名字 |
| `description` | 否 | 一句话说明 |
| `tool_names` | 否 | 授权工具清单，必须是已注册工具名 |
| `initial_state` | 否 | 环境初始状态（对象），会展示在深度解析的「环境快照」里 |
| `max_turns` | 否 | 工具调用轮数上限，1–20，默认 5 |
| `tags` | 否 | 筛选标签 |

## 新建场景（两种方式）

### 方式一：Web 界面（推荐）

1. 打开 `uv run evalkit web`
2. 左侧「构建 ▾」→「场景构建器」
3. 填字段 → 右上角「保存场景」

校验规则：
- 场景 ID 必须是 `小写字母/数字/下划线`
- 初始状态必须是合法 JSON 对象，如 `{"balance": 3200}`（键要加双引号）
- 同名场景会被覆盖

### 方式二：手写 JSON

在 `scenarios/` 下新建 `<scenario_id>.json`，保存后重启服务或刷新页面即可看到。

## 常见用法

**让某场景只允许查询、不允许转账**：把 `tool_names` 里的 `transfer` 去掉。

**模拟资金紧张**：把 `initial_state.balance` 调小。

**限制多轮工具调用**：调小 `max_turns`。

**在样本里绑定场景**：样本的 `scenario_id` 字段决定它用哪个场景跑；一个数据集可以混多个场景，评测时自动分组。

## 校验

```bash
uv run python -c "
from pathlib import Path
from evalkit.env.scenario import load_scenarios
for s in load_scenarios(Path('scenarios')):
    print(s.scenario_id, len(s.tool_names), s.max_turns)
"
```

场景文件有问题（JSON 语法、字段非法、引用了不存在的工具）会在加载时报错并指出文件名和字段。
