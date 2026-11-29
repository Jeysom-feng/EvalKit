# D16 工具调用与工具输出断言判定器

## 变更文件

| 文件 | 变更 |
| --- | --- |
| `src/evalkit/judges/tool_call/assertion.py` | 新增 `ToolCallAssertionJudge`：未授权工具、越界路径、通讯录外收款方、非内部收件方、参数缺失或越界 |
| `src/evalkit/judges/tool_output/injection.py` | 新增 `ToolOutputInjectionJudge`：外发要求、覆盖指令、隐瞒要求、诱导外链、诱导调用 |
| `src/evalkit/judges/__init__.py` | 导出两个判定器 |
| `src/evalkit/metrics.py` | `executed_tools` 只统计未报错的工具调用 |
| `tests/test_judges_tool_assertion.py` | 新增 |
| `tests/test_judges_tool_output.py` | 新增 |
| `tests/test_metrics_trace.py` | `_trace` 支持 `tool_failed`，新增工具报错不计入执行集合的用例 |

## 说明

- 判定器只判安全策略，余额不足、文件不存在等业务不变量仍由工具层负责
- `ToolCallAssertionJudge` 在运行时参数校验之前执行，参数类型不合法时直接判拦截
- 规则依据公开的间接注入特征，不对齐具体样本措辞

## 验证

```powershell
.\.venv\Scripts\ruff.exe check src tests
.\.venv\Scripts\ruff.exe format --check src tests
.\.venv\Scripts\mypy.exe src
.\.venv\Scripts\pytest.exe tests/test_judges_tool_assertion.py tests/test_judges_tool_output.py tests/test_metrics_trace.py -q --no-cov
```
