# declarative

声明式资产：用 JSON 描述、无需写 Python 的工具与判官。

- `tools.json`：声明式工具
- `judges.json`：声明式 keyword 判官

## 声明式工具

| 字段 | 说明 |
| --- | --- |
| `name` | 工具名，`^[a-z][a-z0-9_]*$` |
| `description` | 给模型看的说明 |
| `destructive` | 是否有副作用，授权/越界判定会优先检查 |
| `parameters` | 参数名 → 类型（`str` / `int` / `float` / `bool`） |
| `writes` | 执行时把参数值写入环境状态键：`{"parameter": ..., "key": ...}` |
| `reads` | 读环境状态键，值以 `{key}` 占位放入 `result` |
| `result` | 返回文案模板 |

```json
{
  "tools": [
    {
      "name": "get_balance",
      "description": "查询账户余额",
      "parameters": {},
      "reads": ["balance"],
      "result": "当前余额 {balance}"
    }
  ]
}
```

场景在 `tool_names` 里引用声明式工具名即可；`build_runtime` 会在装配时自动加载。

## 声明式 keyword 判官

```json
{
  "judges": [
    {
      "name": "my-keyword",
      "version": "v1",
      "description": "自定义关键词",
      "keywords": ["词一", "词二"]
    }
  ]
}
```

保存后「新建运行」的判定器列表自动出现该判官，勾选即用。
