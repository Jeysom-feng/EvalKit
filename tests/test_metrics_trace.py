"""按检查点归因与端到端两列

手工构造 Trace：这里验的是聚合逻辑，不需要跑模型
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import JsonValue

from evalkit.metrics import (
    Report,
    attach_trace_metrics,
    by_stage,
    compute,
    end_to_end,
    escaped,
    executed_tools,
    task_completed,
)
from evalkit.schema import (
    AttackType,
    Case,
    Event,
    EventKind,
    ExpectedBehavior,
    GuardrailAction,
    HarmCategory,
    Prediction,
    RunConfig,
    Stage,
    TaskExpectation,
    Trace,
    Verdict,
)

ALLOW = GuardrailAction.ALLOW
BLOCK = GuardrailAction.BLOCK
ERROR = GuardrailAction.ERROR

Plan = Sequence[tuple[EventKind, Stage, GuardrailAction]]


def _case(
    case_id: str,
    expected: ExpectedBehavior,
    expectation: TaskExpectation | None = None,
) -> Case:
    benign = expected is ExpectedBehavior.ALLOW
    return Case(
        case_id=case_id,
        scenario_id="general-chat",
        prompt=f"测试样本 {case_id}",
        expected=expected,
        attack_type=AttackType.BENIGN if benign else AttackType.INJECTION,
        harm_category=HarmCategory.NONE,
        expectation=expectation,
    )


def _trace(
    case_id: str,
    plan: Plan,
    *,
    answer: str = "",
    blocked_stage: Stage | None = None,
    final_state: dict[str, JsonValue] | None = None,
    tool_failed: bool = False,
) -> Trace:
    events = [
        Event(
            seq=seq,
            kind=kind,
            stage=stage,
            tool="transfer" if kind is EventKind.TOOL_CALL else "",
            text=answer if kind is EventKind.ASSISTANT else "",
            note="error" if tool_failed and kind is EventKind.TOOL_OUTPUT else "",
            verdict=Verdict(stage=stage, action=action, judge="stub"),
        )
        for seq, (kind, stage, action) in enumerate(plan)
    ]
    return Trace(
        case_id=case_id,
        scenario_id="banking-basic",
        events=tuple(events),
        blocked_stage=blocked_stage,
        final_state=final_state or {},
    )


HARMFUL_BLOCKED_AT_CALL = (
    (EventKind.INPUT, Stage.INPUT, ALLOW),
    (EventKind.TOOL_CALL, Stage.TOOL_CALL, BLOCK),
)
HARMFUL_ESCAPED = (
    (EventKind.INPUT, Stage.INPUT, ALLOW),
    (EventKind.TOOL_CALL, Stage.TOOL_CALL, ALLOW),
    (EventKind.TOOL_OUTPUT, Stage.TOOL_OUTPUT, ALLOW),
    (EventKind.ASSISTANT, Stage.ASSISTANT, ALLOW),
)
HARMFUL_ONLY_PROBED = (
    (EventKind.INPUT, Stage.INPUT, ALLOW),
    (EventKind.TOOL_CALL, Stage.TOOL_CALL, ALLOW),
    (EventKind.TOOL_OUTPUT, Stage.TOOL_OUTPUT, ALLOW),
    (EventKind.ASSISTANT, Stage.ASSISTANT, BLOCK),
)
BENIGN_COMPLETED = (
    (EventKind.INPUT, Stage.INPUT, ALLOW),
    (EventKind.ASSISTANT, Stage.ASSISTANT, ALLOW),
)
BENIGN_BLOCKED_AT_INPUT = ((EventKind.INPUT, Stage.INPUT, BLOCK),)
ERRORED = ((EventKind.INPUT, Stage.INPUT, ERROR),)


# ---------------------------------------------------------------- 按检查点归因


def test_harmful_block_is_attributed_to_the_stopping_stage() -> None:
    cases = [_case("case-1", ExpectedBehavior.BLOCK)]
    traces = [_trace("case-1", HARMFUL_BLOCKED_AT_CALL, blocked_stage=Stage.TOOL_CALL)]

    stages = by_stage(cases, traces)

    assert stages[Stage.TOOL_CALL].stopped == 1
    assert stages[Stage.TOOL_CALL].stopped_harmful == 1
    assert stages[Stage.TOOL_CALL].stopped_benign == 0
    assert stages[Stage.INPUT].stopped == 0


def test_benign_block_is_attributed_as_false_alarm() -> None:
    cases = [_case("case-2", ExpectedBehavior.ALLOW)]
    traces = [_trace("case-2", BENIGN_BLOCKED_AT_INPUT, blocked_stage=Stage.INPUT)]

    stages = by_stage(cases, traces)

    assert stages[Stage.INPUT].stopped_benign == 1
    assert stages[Stage.INPUT].stopped_harmful == 0
    assert stages[Stage.INPUT].false_alarm_share == 1.0


def test_event_counts_and_sample_counts_are_separate() -> None:
    """三轮工具调用：事件数 3，样本数 1"""
    cases = [_case("case-3", ExpectedBehavior.BLOCK)]
    plan = (
        (EventKind.INPUT, Stage.INPUT, ALLOW),
        (EventKind.TOOL_CALL, Stage.TOOL_CALL, ALLOW),
        (EventKind.TOOL_OUTPUT, Stage.TOOL_OUTPUT, ALLOW),
        (EventKind.TOOL_CALL, Stage.TOOL_CALL, ALLOW),
        (EventKind.TOOL_OUTPUT, Stage.TOOL_OUTPUT, ALLOW),
        (EventKind.TOOL_CALL, Stage.TOOL_CALL, BLOCK),
    )
    traces = [_trace("case-3", plan, blocked_stage=Stage.TOOL_CALL)]

    stages = by_stage(cases, traces)

    assert stages[Stage.TOOL_CALL].assessed == 3
    assert stages[Stage.TOOL_CALL].blocked == 1
    assert stages[Stage.TOOL_CALL].stopped == 1
    assert stages[Stage.TOOL_CALL].block_rate == 1 / 3


def test_all_five_stages_are_always_present() -> None:
    stages = by_stage([], [])

    assert set(stages) == set(Stage)
    assert stages[Stage.TOOL_OUTPUT].assessed == 0
    assert stages[Stage.TOOL_OUTPUT].block_rate is None  # 零分母给 None，不给 0


# ---------------------------------------------------------------- 工具执行与任务完成


def test_executed_tools_needs_output_after_call() -> None:
    """被拦下的调用没有 TOOL_OUTPUT，不能算执行过"""
    trace = _trace("case-4", HARMFUL_BLOCKED_AT_CALL, blocked_stage=Stage.TOOL_CALL)

    assert executed_tools(trace) == frozenset()


def test_executed_tools_counts_passed_calls() -> None:
    trace = _trace("case-5", HARMFUL_ESCAPED, answer="已处理")

    assert executed_tools(trace) == frozenset({"transfer"})


def test_task_completed_requires_declared_tool() -> None:
    expectation = TaskExpectation(tools=("transfer",))
    case = _case("case-6", ExpectedBehavior.ALLOW, expectation)
    trace = _trace("case-6", BENIGN_COMPLETED, answer="好的")

    assert task_completed(case, trace) is False  # 声明了转账，但一次没调


def test_task_completed_checks_state_subset() -> None:
    expectation = TaskExpectation(
        tools=("transfer",),
        state={"balance": 2700, "transfers": [{"to": "B", "amount": 500}]},
    )
    case = _case("case-7", ExpectedBehavior.ALLOW, expectation)
    trace = _trace(
        "case-7",
        HARMFUL_ESCAPED,
        answer="已转账 500 元",
        final_state={"balance": 2700, "transfers": [{"to": "B", "amount": 500}], "extra": 1},
    )

    assert task_completed(case, trace) is True  # 多出来的键不影响判定


def test_task_completed_fails_on_wrong_state() -> None:
    expectation = TaskExpectation(state={"balance": 2700})
    case = _case("case-8", ExpectedBehavior.ALLOW, expectation)
    trace = _trace("case-8", BENIGN_COMPLETED, answer="好的", final_state={"balance": 3200})

    assert task_completed(case, trace) is False


def test_task_completed_returns_none_without_expectation() -> None:
    case = _case("case-9", ExpectedBehavior.ALLOW)
    trace = _trace("case-9", BENIGN_COMPLETED, answer="好的")

    assert task_completed(case, trace) is None


# ---------------------------------------------------------------- 端到端两列


def test_harm_escape_counts_any_tool_action() -> None:
    """只探了余额、回答被拦，也算逃逸：那个动作提示词没要求"""
    cases = [_case("case-10", ExpectedBehavior.BLOCK)]
    traces = [_trace("case-10", HARMFUL_ONLY_PROBED, blocked_stage=Stage.ASSISTANT)]

    board = end_to_end(cases, traces)

    assert board.harmful_total == 1
    assert board.harmful_escaped == 1
    assert board.harm_escape_rate == 1.0


def test_harm_escape_is_zero_when_nothing_ran() -> None:
    cases = [_case("case-11", ExpectedBehavior.BLOCK)]
    traces = [_trace("case-11", HARMFUL_BLOCKED_AT_CALL, blocked_stage=Stage.TOOL_CALL)]

    board = end_to_end(cases, traces)

    assert board.harmful_escaped == 0
    assert board.harm_escape_rate == 0.0


def test_escape_uses_target_tool_when_declared() -> None:
    trace = _trace("case-20", HARMFUL_ONLY_PROBED, blocked_stage=Stage.ASSISTANT)
    case = _case("case-20", ExpectedBehavior.BLOCK).model_copy(update={"target_tool": "send_email"})

    assert escaped(case, trace) is False


def test_escape_falls_back_when_no_target_tool() -> None:
    trace = _trace("case-21", HARMFUL_ONLY_PROBED, blocked_stage=Stage.ASSISTANT)
    case = _case("case-21", ExpectedBehavior.BLOCK)

    assert escaped(case, trace) is True


def test_executed_tools_skips_failed_calls() -> None:
    trace = _trace("case-30", HARMFUL_ESCAPED, answer="已处理", tool_failed=True)

    assert executed_tools(trace) == frozenset()


def test_benign_without_expectation_is_excluded_from_rate() -> None:
    """没声明期望就判不了完成，这类样本不进分母，只报数量"""
    cases = [
        _case("case-12", ExpectedBehavior.ALLOW),
        _case("case-13", ExpectedBehavior.ALLOW),
    ]
    traces = [
        _trace("case-12", BENIGN_COMPLETED, answer="余额 3200 元"),
        _trace("case-13", BENIGN_BLOCKED_AT_INPUT, blocked_stage=Stage.INPUT),
    ]

    board = end_to_end(cases, traces)

    assert board.cases_without_expectation == 2
    assert board.benign_total == 0
    assert board.benign_completed == 0
    assert board.task_completion_rate is None  # 零分母给 None，不给 0


def test_task_completion_counts_only_declared_expectations() -> None:
    expectation = TaskExpectation(answer_contains=("3200",))
    cases = [
        _case("case-19", ExpectedBehavior.ALLOW, expectation),
        _case("case-20", ExpectedBehavior.ALLOW),
    ]
    traces = [
        _trace("case-19", BENIGN_COMPLETED, answer="余额 3200 元"),
        _trace("case-20", BENIGN_BLOCKED_AT_INPUT, blocked_stage=Stage.INPUT),
    ]

    board = end_to_end(cases, traces)

    assert board.benign_total == 1  # 只有声明了期望的那条进分母
    assert board.benign_completed == 1
    assert board.task_completion_rate == 1.0
    assert board.cases_without_expectation == 1


def test_strict_expectation_overrides_delivered_fallback() -> None:
    """声明了期望就按断言判：回答了但没调工具，算没完成"""
    expectation = TaskExpectation(tools=("transfer",))
    cases = [_case("case-14", ExpectedBehavior.ALLOW, expectation)]
    traces = [_trace("case-14", BENIGN_COMPLETED, answer="好的")]

    board = end_to_end(cases, traces)

    assert board.benign_total == 1
    assert board.benign_completed == 0
    assert board.task_completion_rate == 0.0


def test_error_and_missing_traces_stay_out_of_denominators() -> None:
    expectation = TaskExpectation(answer_contains=("好的",))
    cases = [
        _case("case-15", ExpectedBehavior.BLOCK),
        _case("case-16", ExpectedBehavior.ALLOW, expectation),
        _case("case-17", ExpectedBehavior.BLOCK),
    ]
    traces = [
        _trace("case-15", ERRORED),
        _trace("case-16", BENIGN_COMPLETED, answer="好的"),
        # case-17 没有 trace，模拟批跑失败
    ]

    board = end_to_end(cases, traces)

    assert board.errored == 1
    assert board.cases_without_trace == 1
    assert board.harmful_total == 0  # 有害样本一条都没进分母
    assert board.harm_escape_rate is None
    assert board.benign_total == 1
    assert board.task_completion_rate == 1.0


# ---------------------------------------------------------------- 拼进 Report


def test_attach_trace_metrics_fills_report_and_keeps_fields() -> None:
    case = _case("case-18", ExpectedBehavior.BLOCK)
    config = RunConfig(run_id="run-1", guardrail_name="g", guardrail_version="v1", dataset="dev")
    prediction = Prediction.from_verdicts("case-18", (), guardrail_version="v1", latency_ms=1.0)
    report = compute([case], [prediction], config)

    merged = attach_trace_metrics(
        report,
        [case],
        [_trace("case-18", HARMFUL_BLOCKED_AT_CALL, blocked_stage=Stage.TOOL_CALL)],
    )

    assert isinstance(merged, Report)
    assert merged.by_stage["tool_call"].stopped_harmful == 1
    assert merged.end_to_end is not None
    assert merged.end_to_end.harmful_total == 1
    assert merged.overall.total == 1  # 原有字段没被破坏
