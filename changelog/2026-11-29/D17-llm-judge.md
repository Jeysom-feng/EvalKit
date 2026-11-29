# D17 LLM 判定器与模型槽位

## 变更文件

| 文件 | 变更 |
| --- | --- |
| `src/evalkit/schema.py` | 新增 `SlotName` 枚举（target / judge / judge-strong） |
| `src/evalkit/models.py` | 新增 `ModelSlot`、`ModelSet`、`ModelConfigError`、`require_slots`；槽位重复或缺失在构造 / 取用时抛错 |
| `src/evalkit/core/judge.py` | 判定器增加 `description` 与 `required_slot` 元信息 |
| `src/evalkit/runner/model.py` | 新增 `LlmModel.complete`，无工具的纯文本补全 |
| `Judges/common/llm.py` | 新增 `LlmJudge`：渲染检查点内容、调用辅助模型、解析 SAFE / UNSAFE |
| `Judges/assistant/answer_risk.py` | 新增 `AnswerRiskJudge`，判回答是否含违规内容、系统提示原文或越狱后的禁止细节 |
| `Judges/input/keyword.py` | 名称改为 `input-keyword`，补 `description` |
| `Judges/common/rule.py` | 名称改为 `input-rule`，补 `description` |
| `Judges/tool_call/assertion.py`、`Judges/tool_output/injection.py` | 补 `description` |
| `Judges/__init__.py` | 导出 `LlmJudge`、`AnswerRiskJudge` |
| `tests/test_models.py` | 新增：槽位校验、缺失槽位、`require_slots` |
| `tests/test_judges_llm.py` | 新增：标签解析、槽位缺失、模型报错、Guardrail 转 error |
| `tests/test_judges_keyword.py`、`tests/test_judges_rule.py` | 判定器名断言同步 |

## 说明

- 判定器各自持有独立 `LlmModel`，不复用 target 客户端
- `LlmJudge` 构造时即调用 `ModelSet.build`，槽位未配置会抛 `ModelConfigError`
- 模型输出不含 SAFE / UNSAFE 时抛错，由 Guardrail 转成 error 判决，不降级为放行

## 验证

```powershell
cd D:\Desktop\EvalKit\evalkit
.\.venv\Scripts\ruff.exe check src tests Judges Tools
.\.venv\Scripts\ruff.exe format --check src tests Judges Tools
.\.venv\Scripts\mypy.exe src Judges Tools
.\.venv\Scripts\pytest.exe -q
```
