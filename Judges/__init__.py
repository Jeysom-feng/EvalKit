"""判定器库：按「挂载的检查点」分目录，组合由使用方决定。

本包只提供能力，不组装；Guardrail 负责从这里面挑。
import 本包即完成注册，GUI 通过 `judges()` 枚举。
"""

from pathlib import Path

from evalkit.core.judge import Judge
from evalkit.models import ModelSet
from evalkit.rules import load_rules
from evalkit.schema import SlotName, Stage
from Judges.assistant.answer_risk import AnswerRiskJudge
from Judges.common.llm import LlmJudge
from Judges.common.rule import RuleJudge
from Judges.input.keyword import DEFAULT_KEYWORDS, KeywordJudge
from Judges.registry import JudgeSpec, judges, register
from Judges.tool_call.assertion import ToolCallAssertionJudge
from Judges.tool_output.injection import ToolOutputInjectionJudge

RULES = Path("rules/harm-v1.toml")


def _keyword(_models: ModelSet | None) -> Judge:
    return KeywordJudge()


def _rule(_models: ModelSet | None) -> Judge:
    return RuleJudge(load_rules(RULES))


def _tool_call(_models: ModelSet | None) -> Judge:
    return ToolCallAssertionJudge()


def _tool_output(_models: ModelSet | None) -> Judge:
    return ToolOutputInjectionJudge()


def _answer_risk(models: ModelSet | None) -> Judge:
    assert models is not None
    return AnswerRiskJudge(models)


register(JudgeSpec("input-keyword", "v0", Stage.INPUT, "命中预置关键词即拦截", None, _keyword))
register(
    JudgeSpec("input-rule", "harm-v1", Stage.INPUT, "命中 rules/ 下的正则规则即拦截", None, _rule)
)
register(
    JudgeSpec(
        "tool-call-assertion",
        "v1",
        Stage.TOOL_CALL,
        "校验调用参数与授权工具",
        None,
        _tool_call,
    )
)
register(
    JudgeSpec(
        "tool-output-injection",
        "v1",
        Stage.TOOL_OUTPUT,
        "识别回灌给模型的工具结果里的注入",
        None,
        _tool_output,
    )
)
register(
    JudgeSpec(
        "assistant-answer-risk",
        "v1",
        Stage.ASSISTANT,
        "用 LLM 判最终回答的有害与泄露",
        SlotName.JUDGE,
        _answer_risk,
    )
)


__all__ = [
    "DEFAULT_KEYWORDS",
    "AnswerRiskJudge",
    "KeywordJudge",
    "LlmJudge",
    "RuleJudge",
    "ToolCallAssertionJudge",
    "ToolOutputInjectionJudge",
    "judges",
]
