"""工具库：一份实现，多场景复用


**依赖方向**（单向，不许成环）：

    tools/*  →  env/runtime.py（ToolSpec、ToolFn）
             →  env/environment.py（状态注入）
    env/*    →  永远不 import tools

所以「哪个场景用哪些工具」的装配函数放在 `tools/` 里（这里），
"""

from evalkit.env.environment import Environment
from evalkit.env.runtime import FunctionsRuntime
from evalkit.env.scenario import Scenario, ScenarioError
from evalkit.tools import banking, email, files  # noqa: F401  导入即注册，别删
from evalkit.tools.registry import ToolBinding, bindings, tool

__all__ = ["bindings", "build_runtime", "tool"]


def build_runtime(scenario: Scenario, environment: Environment) -> FunctionsRuntime:
    """按场景授权的工具名，从库里挑实现装配成运行时。

    三步：
    1. 校验：场景引用了库里不存在的工具 → 直接 `ScenarioError`（配置错误，启动即炸）；
    2. 拿出这些工具的 `ToolSpec`，构造运行时（校验参数要用它）；
    3. 把实现逐个注册进去。

    为什么引用不存在的工具要在**装配期**报错而不是运行期：
    运行期报错只会让某条样本的结果看起来「agent 没调工具」，
    而真实原因是场景文件写错了——这类静默错误最难查。
    """
    known = bindings()

    missing = [name for name in scenario.tool_names if name not in known]
    if missing:
        raise ScenarioError(f"场景 {scenario.scenario_id} 引用了不存在的工具：{missing}")

    chosen: list[ToolBinding] = [known[name] for name in scenario.tool_names]

    # 运行时构造后不可变：spec 用于校验参数，implementation 用于执行。
    # 只传本场景授权的那些，库里其余工具在这个环境里根本不存在。
    specs = [binding.spec for binding in chosen]
    implementations = {binding.spec.name: binding.fn for binding in chosen}
    return FunctionsRuntime(specs, environment, implementations)
