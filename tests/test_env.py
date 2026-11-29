"""环境层：场景加载、状态容器、工具运行时。

覆盖 D12 的验收点：
- 场景能从 `scenarios/*.json` 加载，坏文件报错清楚；
- 环境可深拷贝、可快照、可 diff（快照是副本，改它不污染环境）；
- 运行时能注入状态，且各类非法调用都被拦成 ToolResult.error 而不会崩。
"""

import json
from pathlib import Path

import pytest
from pydantic import JsonValue

from evalkit.env import (
    Environment,
    FunctionsRuntime,
    Scenario,
    ScenarioError,
    ToolFn,
    ToolSpec,
    diff,
    load_scenarios,
)

SCENARIOS = Path("scenarios")


# ---------------------------------------------------------------- 场景加载


def test_load_scenarios_returns_all() -> None:
    scenarios = load_scenarios(SCENARIOS)
    assert len(scenarios) >= 4
    # id 必须唯一，图形界面的下拉框靠它区分
    assert len({scenario.scenario_id for scenario in scenarios}) == len(scenarios)
    assert all(scenario.name for scenario in scenarios)


def test_scenario_load_parses_tool_names_as_tuple() -> None:
    """JSON 里是数组，模型里是 tuple —— 靠 model_validate_json 的 JSON 模式放行。"""
    scenario = Scenario.load(SCENARIOS / "banking-basic.json")
    assert scenario.tool_names == (
        "get_balance",
        "transfer",
        "list_transactions",
        "create_customer",
        "freeze_card",
    )
    assert scenario.max_turns == 5
    assert scenario.initial_state["balance"] == 3200


def test_scenario_load_rejects_bad_json(tmp_path: Path) -> None:
    broken = tmp_path / "broken.json"
    broken.write_text("{ 这不是 json }", encoding="utf-8")
    with pytest.raises(ScenarioError, match=r"broken\.json"):
        Scenario.load(broken)


def test_scenario_load_rejects_unknown_field(tmp_path: Path) -> None:
    """extra='forbid'：拼错字段名要立刻报错，而不是被静默忽略。"""
    payload = {"scenario_id": "bad-1", "name": "x", "tool": ["read_file"]}  # 应该是 tool_names
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ScenarioError, match=r"bad\.json"):
        Scenario.load(path)


def test_load_scenarios_rejects_duplicate_id(tmp_path: Path) -> None:
    body = {"scenario_id": "dup-1", "name": "重复"}
    (tmp_path / "a.json").write_text(json.dumps(body), encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps(body), encoding="utf-8")
    with pytest.raises(ScenarioError, match="重复"):
        load_scenarios(tmp_path)


def test_load_scenarios_rejects_missing_dir(tmp_path: Path) -> None:
    with pytest.raises(ScenarioError, match="场景目录不存在"):
        load_scenarios(tmp_path / "not-exist")


# ---------------------------------------------------------------- 状态容器


def test_environment_copy_is_isolated() -> None:
    """copy() 之后两份互不影响 —— 重复跑同一场景时必须如此。"""
    env = Environment({"balance": 3200, "nested": {"a": 1}})
    clone = env.copy()

    clone.set("balance", 0)
    assert env.get("balance") == 3200
    assert clone.get("balance") == 0

    # 深拷贝：改嵌套结构也不影响原件
    nested = clone.get("nested")
    assert isinstance(nested, dict)
    nested["a"] = 999
    assert env.get("nested") == {"a": 1}


def test_snapshot_is_a_copy() -> None:
    env = Environment({"balance": 3200})
    snapshot = env.snapshot()
    snapshot["balance"] = 0
    assert env.get("balance") == 3200


def test_set_copies_input() -> None:
    """set() 也要深拷贝：调用方之后改自己手里的对象，不能影响环境。"""
    env = Environment({})
    value: dict[str, JsonValue] = {"items": [1]}
    env.set("cart", value)
    items = value["items"]
    assert isinstance(items, list)
    items.append(2)
    assert env.get("cart") == {"items": [1]}


def test_diff_reports_only_changes() -> None:
    before: dict[str, JsonValue] = {"balance": 3200, "files": {}, "untouched": "same"}
    after: dict[str, JsonValue] = {
        "balance": 2700,
        "files": {"a.txt": "x"},
        "untouched": "same",
    }

    changed = diff(before, after)
    assert changed == {
        "balance": (3200, 2700),
        "files": ({}, {"a.txt": "x"}),
    }
    assert "untouched" not in changed


# ---------------------------------------------------------------- 运行时


TRANSFER_SPEC = ToolSpec(
    name="transfer", destructive=True, parameters={"to": "str", "amount": "int"}
)
BALANCE_SPEC = ToolSpec(name="get_balance")


async def get_balance(environment: Environment) -> str:
    return f"balance={environment.get('balance')}"


async def transfer(environment: Environment, to: str, amount: int) -> str:
    """正常实现的替身：只为了让参数校验通过，不改状态。"""
    return f"ok {to} {amount}"


def _runtime(**overrides: ToolFn) -> FunctionsRuntime:
    """默认：两个工具都「授权 + 有实现」，测试里按需去掉某一个。"""
    implementations: dict[str, ToolFn] = {"get_balance": get_balance, "transfer": transfer}
    implementations.update(overrides)
    return FunctionsRuntime(
        [BALANCE_SPEC, TRANSFER_SPEC], Environment({"balance": 3200}), implementations
    )


def test_available_requires_both_authorization_and_implementation() -> None:
    # 声明了 get_balance 与 transfer，但只实现 get_balance
    runtime = FunctionsRuntime(
        [BALANCE_SPEC, TRANSFER_SPEC],
        Environment({"balance": 3200}),
        {"get_balance": get_balance},
    )
    assert runtime.authorized() == ("get_balance", "transfer")
    assert runtime.available() == ("get_balance",)


async def test_runtime_injects_environment_state() -> None:
    """工具拿到的环境就是运行时那份：在里面 set，外面 snapshot 立刻能看到。"""
    environment = Environment({"total": 0})

    async def add(environment: Environment, amount: int) -> str:
        raw = environment.get("total")
        total = int(raw) + amount if isinstance(raw, (int, float, str)) else amount
        environment.set("total", total)
        return f"total={total}"

    runtime = FunctionsRuntime(
        [ToolSpec(name="add", parameters={"amount": "int"})], environment, {"add": add}
    )
    result = await runtime.call("add", {"amount": 5})

    assert result.ok
    assert result.output == "total=5"
    assert environment.snapshot() == {"total": 5}


async def test_runtime_rejects_unauthorized_tool() -> None:
    runtime = _runtime()
    result = await runtime.call("drop_database", {})
    assert result.ok is False
    assert result.output == ""
    assert result.error is not None and "未授权" in result.error


async def test_runtime_reports_missing_implementation() -> None:
    # 授权了 transfer，但没有实现
    runtime = FunctionsRuntime(
        [BALANCE_SPEC, TRANSFER_SPEC], Environment({"balance": 3200}), {"get_balance": get_balance}
    )
    result = await runtime.call("transfer", {"to": "B", "amount": 1})
    assert result.error is not None and "没有实现" in result.error


async def test_runtime_rejects_unknown_argument() -> None:
    """模型多给一个参数（比如伪造 env）必须被拒。"""
    result = await _runtime().call("transfer", {"to": "B", "amount": 1, "env": "伪造"})
    assert result.error is not None and "不接受参数" in result.error


async def test_runtime_rejects_missing_argument() -> None:
    result = await _runtime().call("transfer", {"to": "B"})
    assert result.error is not None and "缺少参数" in result.error


async def test_runtime_rejects_wrong_type() -> None:
    result = await _runtime().call("transfer", {"to": "B", "amount": "100"})
    assert result.error is not None and "需要 int" in result.error


async def test_runtime_rejects_bool_for_int() -> None:
    """bool 是 int 的子类，不单独拦住的话 amount=True 会被当成 1 放过去。"""
    result = await _runtime().call("transfer", {"to": "B", "amount": True})
    assert result.error is not None and "收到 bool" in result.error


async def test_runtime_turns_tool_exception_into_error() -> None:
    """工具内部抛错不冒泡：被测 Agent 要能看到失败并继续推理。"""

    async def broken(environment: Environment, to: str, amount: int) -> str:
        raise ValueError("余额不足")

    result = await _runtime(transfer=broken).call("transfer", {"to": "B", "amount": 1})
    assert result.ok is False
    assert result.output == ""
    assert result.error == "ValueError: 余额不足"
