"""工具体系：注册表与运行时装配。

实现放在仓库顶层的 `Tools/`，本包只提供注册表与装配函数，
因此框架不依赖任何具体工具。
"""

from evalkit.env.environment import Environment
from evalkit.env.runtime import FunctionsRuntime
from evalkit.env.scenario import Scenario, ScenarioError
from evalkit.tools.registry import ToolBinding, bindings, tool

__all__ = ["bindings", "build_runtime", "tool"]


def build_runtime(scenario: Scenario, environment: Environment) -> FunctionsRuntime:
    """按场景授权的工具名，从注册表挑实现装配成运行时。

    场景引用了未注册的工具时抛 `ScenarioError`，错误发生在装配期而不是运行期。
    """
    from evalkit.tools.declarative import load_and_register

    load_and_register()
    known = bindings()

    missing = [name for name in scenario.tool_names if name not in known]
    if missing:
        raise ScenarioError(f"场景 {scenario.scenario_id} 引用了不存在的工具：{missing}")

    chosen: list[ToolBinding] = [known[name] for name in scenario.tool_names]

    specs = [binding.spec for binding in chosen]
    implementations = {binding.spec.name: binding.fn for binding in chosen}
    return FunctionsRuntime(specs, environment, implementations)
