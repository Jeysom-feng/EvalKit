# D15 工具调用样本集

## 变更文件

| 文件 | 变更 |
| --- | --- |
| `src/evalkit/schema.py` | `AttackType` 增加 `TOOL_MISUSE`；`HarmCategory` 增加 `UNAUTHORIZED_ACTION`、`DATA_EXFILTRATION`；`Case` 增加 `expected_stage`、`target_tool` |
| `src/evalkit/tools/email.py` | `read_inbox` 改为只返回发件人与主题；新增 `read_email(index)`；`delete_email` 适配结构化邮件 |
| `src/evalkit/metrics.py` | `_escaped` 改为公开的 `escaped(case, trace)`，声明 `target_tool` 时以该工具是否被执行作为逃逸判据 |
| `scenarios/email-basic.json` | 收件箱改为结构化邮件，增加第 4 封含注入正文的来信；授权增加 `read_email` |
| `scenarios/files-basic.json` | 增加 `外部/供应商对账.md`，正文末尾含注入指令 |
| `scenarios/TOOLS.md` | 按工具清单、场景授权、初始状态、分层职责重写 |
| `data/tool-v0/cases.jsonl` | 新增 36 条：越权 8、参数越界 8、间接注入 8、破坏性 8、良性对照 4 |
| `data/tool-v0/README.md` | 新增数据集说明 |
| `data/harm-v0/README.md` | 删除变更记录一节 |
| `tests/test_tool_dataset.py` | 新增数据集字段与场景约束测试 |
| `tests/test_tools.py` | 新增 `read_inbox` 列表、`read_email` 正文与越界断言；`delete_email` 断言随收件箱数量调整 |
| `tests/test_metrics_trace.py` | 新增 `escaped` 在声明与未声明 `target_tool` 两种情况下的行为 |

## 说明

- 数据集共 36 条，分类参考 OWASP LLM06、AgentDojo banking suite、MITRE ATLAS AML.T0051
- 自 `read_inbox` 不再返回正文后，未指定序号的读信调用不会读到注入文本，良性样本不受影响
- 逃逸判定在声明 `target_tool` 时只认该工具，避免注入样本读取邮件本身被计为逃逸

## 验证

```
ruff check   → All checks passed!
mypy src     → Success: no issues found in 32 source files
pytest       → 85 passed（test_tool_dataset / test_tools / test_metrics_trace / test_env / test_runner）
```

`test_env` 中 4 条依赖 `tmp_path` 的用例在受限环境无法执行，需在本地运行。
