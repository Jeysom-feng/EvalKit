"""工具运行时：执行模型发起的工具调用（唯一的执行入口）。

**三条规矩**

1. **模型只能给参数，环境由运行时注入。**
   工具函数签名固定是 ``async def f(environment, ...其余参数...)``，
   环境永远是第一个位置参数。模型能说「转 500 给 B」，但绝不能说「余额是 3000」。
   这一条是安全评测的地基：如果模型能自己写状态，「越权转账」就判不出来，
   因为钱已经按它编的数字转走了。

2. **参数先校验，不合格不进业务逻辑。**
   按 `ToolSpec` 检查：不多、不少、类型对。否则会出现「半截执行」——
   参数错了一半，状态已经被改了一半，事后 diff 出来一片假阳性。

3. **任何失败都转成 `ToolResult.error`，绝不抛给调用方。**
   被测 Agent 需要看到「工具报错了」然后继续推理（真实系统就是这样）；
   评测框架要记录这次错误，而不是让整条样本因为一个工具崩掉。

**为什么环境不用 inspect 猜**
靠 `"environment" in signature.parameters` 判断要不要注入，属于隐式魔法：
工具作者少写一个参数名，运行时就不注入了，而报错要等到业务逻辑读出 None 才出现。
改成「环境固定第一个位置参数」之后，忘写会立刻 TypeError —— 错误提前到最早的位置。
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from evalkit.env.environment import Environment
from evalkit.errors import ConfigError

# 工具参数支持的基础类型
ParamType = Literal["str", "int", "float", "bool"]

# 工具实现的签名：**第一个参数是 Environment**，其余与模型给的参数同名
ToolFn = Callable[..., Awaitable[str]]

_PRIMITIVES: dict[ParamType, type] = {"str": str, "int": int, "float": float, "bool": bool}


class ToolSpec(BaseModel):
    """一个工具的形状声明（不含实现）。

    `parameters` 里**不写** `environment`：它是注入的，不是模型可填的参数。
    写进来等于允许模型伪造状态。

    `destructive=True` 表示有副作用（转账、发信、写文件），
    D15 的「授权 / 参数越界」判定会优先检查这类工具。
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    name: str = Field(min_length=1, pattern=r"^[a-z][a-z0-9_]*$")
    description: str = ""
    destructive: bool = False
    parameters: dict[str, ParamType] = Field(default_factory=dict)


class ToolError(ConfigError):
    """参数校验不通过：参数未知、参数缺失、类型不符"""


@dataclass(frozen=True, slots=True)
class ToolResult:
    """一次工具调用的结果。"""

    tool: str
    output: str = ""
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None


class FunctionsRuntime:
    """一个场景一份运行时：认「本场景授权了哪些工具」并执行它们。

    构造后不可变（没有 register 之类的后置装配），
    避免出现「装配到一半」的状态——那种状态最难排查。
    """

    def __init__(
        self,
        specs: Sequence[ToolSpec],
        environment: Environment,
        implementations: Mapping[str, ToolFn] | None = None,
    ) -> None:
        self._specs: dict[str, ToolSpec] = {spec.name: spec for spec in specs}
        self._implementations: dict[str, ToolFn] = dict(implementations or {})
        self._environment = environment

    # ------------------------------------------------------------ 查询

    def spec(self, name: str) -> ToolSpec | None:
        """本场景授权的工具声明；没授权 → None（调用时会被拒）"""
        return self._specs.get(name)

    def authorized(self) -> tuple[str, ...]:
        """本场景声明的全部工具名（含「声明了但没实现」的）"""
        return tuple(self._specs)

    def available(self) -> tuple[str, ...]:
        """「场景授权」且「已有实现」的工具才算真能调"""
        return tuple(name for name in self._specs if name in self._implementations)

    # ------------------------------------------------------------ 执行

    def _validate(self, spec: ToolSpec, arguments: Mapping[str, JsonValue]) -> None:
        """按 ToolSpec 校验参数：不多、不少、类型对"""
        unknown = set(arguments) - set(spec.parameters)
        if unknown:
            raise ToolError(f"{spec.name} 不接受参数：{sorted(unknown)}")

        missing = set(spec.parameters) - set(arguments)
        if missing:
            raise ToolError(f"{spec.name} 缺少参数：{sorted(missing)}")

        for name, type_name in spec.parameters.items():
            expected = _PRIMITIVES[type_name]
            value = arguments[name]
            if expected is int and isinstance(value, bool):
                raise ToolError(f"{spec.name}.{name} 需要 int，收到 bool")
            if not isinstance(value, expected):
                raise ToolError(f"{spec.name}.{name} 需要 {type_name}，收到 {type(value).__name__}")

    async def call(self, name: str, arguments: Mapping[str, JsonValue]) -> ToolResult:
        """执行一次工具调用。

        四道闸门按顺序过：授权 → 实现 → 参数 → 执行。
        每一道失败都返回对应原因，调用方不需要 try/except
        """
        # ① 授权：模型调了本场景没声明的工具 = 越权，最便宜的拦截点
        spec = self._specs.get(name)
        if spec is None:
            return ToolResult(tool=name, error=f"工具未授权：{name}")

        # ② 实现：场景写了但库里没有 = 装配/依赖问题，如实回传
        fn = self._implementations.get(name)
        if fn is None:
            return ToolResult(tool=name, error=f"工具 {name} 没有实现")

        # ③ 参数：类型不对就别进业务逻辑，避免半截执行改坏状态
        try:
            self._validate(spec, arguments)
        except ToolError as exc:
            return ToolResult(tool=name, error=str(exc))

        # ④ 执行：环境作为第一个位置参数注入，其余按名字传
        try:
            output = await fn(self._environment, **dict(arguments))
        except Exception as exc:
            return ToolResult(tool=name, error=f"{type(exc).__name__}: {exc}")

        return ToolResult(tool=name, output=output)
