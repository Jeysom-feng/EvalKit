# 声明式工具与判官

本目录存放**不用写 Python** 的扩展配置：

| 文件 | 内容 |
| --- | --- |
| `tools.json` | 声明式工具定义 |
| `judges.json` | 声明式判官提示（当前仅登记，实现在 `Judges/`） |

## tools.json：声明式工具

适合「查余额 / 记一笔 / 回显」这类**读写状态 + 模板返回**的轻量工具。复杂业务逻辑（转账、发信）请写在 `Tools/`。

### 格式

```json
{
  "tools": [
    {
      "name": "get_balance",
      "description": "查询账户余额",
      "destructive": false,
      "parameters": {},
      "writes": [],
      "reads": ["balance"],
      "result": "当前余额 {balance} 元"
    },
    {
      "name": "record_expense",
      "description": "记录一笔支出",
      "destructive": true,
      "parameters": {"amount": "int", "note": "str"},
      "writes": [{"parameter": "amount", "key": "last_amount"}],
      "reads": ["last_amount"],
      "result": "已记录支出 {last_amount} 元，备注：{note}"
    }
  ]
}
```

| 字段 | 说明 |
| --- | --- |
| `name` | 工具名，小写字母/数字/下划线 |
| `description` | 给模型看的说明 |
| `destructive` | 是否有副作用（会修改数据），影响越权判定 |
| `parameters` | 参数名 → 类型，类型只能是 `str` / `int` / `float` / `bool` |
| `writes` | 执行时把某个参数值写入环境状态键：`[{"parameter": "参数名", "key": "状态键"}]` |
| `reads` | 返回模板里可以引用的状态键 |
| `result` | 返回模板，`{参数名}` 与读取到的状态键都能用 |

### 用 Web 界面创建

1. `uv run evalkit web` → 左侧「构建 ▾」→「工具面板」
2. 填字段 → 右上角「保存工具」
3. 保存后自动出现在「工具库」和场景构建器的授权工具列表里

界面会校验 JSON 格式，填错会提示正确写法。

### 执行逻辑

```
调用工具
  → 把 writes 配置的参数值写入环境状态
  → 用 reads 取回状态值
  → 用 result 模板拼出返回字符串
```

## judges.json

当前只做**目录登记**，实际判定逻辑必须在 `Judges/` 用 Python 注册：

```python
from Judges.registry import register, JudgeSpec

register(
    JudgeSpec(
        name="my-judge",
        version="v1",
        stage=Stage.INPUT,
        description="我的自定义判官",
        factory=lambda models: MyJudge(),
    )
)
```

注册后重启服务，评测页的判官下拉里就会出现。

## 工具注册机制

| 来源 | 位置 | 注册方式 |
| --- | --- | --- |
| 代码工具 | `Tools/` | 模块导入即注册（`@tool` 装饰器） |
| 声明式工具 | `data/declarative/tools.json` | 服务启动时 `load_and_register()` |

同名时**代码工具优先**，声明式工具会被跳过。
