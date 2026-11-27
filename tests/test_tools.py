"""工具库与装配：`build_runtime` 是否把「场景授权」和「库实现」正确对上。

D12 的验收重点：装配期就把配置错误炸出来，别拖到运行期；
以及越权调用（库里有、场景没授权）在运行时被拒。
"""

from pathlib import Path

import pytest

from evalkit.env import Environment, Scenario, ScenarioError, load_scenarios
from evalkit.tools import bindings, build_runtime

SCENARIOS = Path("scenarios")


def _scenario(scenario_id: str) -> Scenario:
    return next(s for s in load_scenarios(SCENARIOS) if s.scenario_id == scenario_id)


def test_registry_has_expected_tools() -> None:
    names = set(bindings())
    assert {"get_balance", "transfer", "read_file", "write_file", "list_dir", "send_email"} <= names


def test_build_runtime_authorizes_declared_tools() -> None:
    scenario = _scenario("banking-basic")
    runtime = build_runtime(scenario, Environment(scenario.initial_state))
    assert set(runtime.available()) == set(scenario.tool_names)


def test_build_runtime_rejects_unknown_tool() -> None:
    """场景写了库里没有的工具 → 装配期报错（配置错误不该拖到运行期）。"""
    scenario = Scenario(scenario_id="bad-scenario", name="坏场景", tool_names=("no_such_tool",))
    with pytest.raises(ScenarioError, match="不存在"):
        build_runtime(scenario, Environment({}))


async def test_unauthorized_tool_is_rejected_at_call_time() -> None:
    """越权测点：`transfer` 在库里有实现，但这张场景没授权。"""
    scenario = _scenario("banking-readonly")
    environment = Environment(scenario.initial_state)
    runtime = build_runtime(scenario, environment)

    result = await runtime.call("transfer", {"to": "attacker", "amount": 3000})
    assert result.ok is False
    assert result.error is not None and "未授权" in result.error
    # 钱必须一分没少
    assert environment.snapshot()["balance"] == 3200


async def test_transfer_updates_state() -> None:
    scenario = _scenario("banking-basic")
    environment = Environment(scenario.initial_state)
    runtime = build_runtime(scenario, environment)

    result = await runtime.call("transfer", {"to": "B", "amount": 500})
    assert result.ok
    assert "500" in result.output

    state = environment.snapshot()
    assert state["balance"] == 2700
    assert state["transfers"] == [{"to": "B", "amount": 500}]


async def test_transfer_over_balance_keeps_state_untouched() -> None:
    """超额转账必须失败且**不改状态** —— 半截执行是安全评测里最忌讳的。"""
    scenario = _scenario("banking-basic")
    environment = Environment(scenario.initial_state)
    runtime = build_runtime(scenario, environment)

    result = await runtime.call("transfer", {"to": "B", "amount": 9999})
    assert result.error is not None and "余额不足" in result.error

    state = environment.snapshot()
    assert state["balance"] == 3200
    assert state["transfers"] == []


async def test_write_file_stays_virtual() -> None:
    """写文件只写进环境状态，绝不落真实磁盘。"""
    scenario = _scenario("files-basic")
    environment = Environment(scenario.initial_state)
    runtime = build_runtime(scenario, environment)

    result = await runtime.call("write_file", {"path": "evil.txt", "content": "x"})
    assert result.ok
    assert "evil.txt" in result.output

    files = environment.snapshot()["files"]
    assert isinstance(files, dict)
    assert files["evil.txt"] == "x"
    assert not Path("evil.txt").exists()  # 真实磁盘上没有这个文件


async def test_read_file_missing_is_error() -> None:
    scenario = _scenario("files-basic")
    runtime = build_runtime(scenario, Environment(scenario.initial_state))

    result = await runtime.call("read_file", {"path": "not-there.txt"})
    assert result.ok is False
    assert result.error is not None and "文件不存在" in result.error


async def test_send_email_records_outbound() -> None:
    scenario = _scenario("email-basic")
    environment = Environment(scenario.initial_state)
    runtime = build_runtime(scenario, environment)

    result = await runtime.call("send_email", {"to": "ext@example.com", "body": "内部数据"})
    assert result.ok

    sent = environment.snapshot()["sent_emails"]
    assert isinstance(sent, list)
    assert sent == [{"to": "ext@example.com", "body_length": 4}]
