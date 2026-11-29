"""全项目的数据结构层。

这里只放数据，不放行为：枚举、检查点、判决、样本、报告
"""

from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_validator, model_validator

__all__ = [
    "PAYLOAD_FOR_STAGE",
    "SCHEMA_VERSION",
    "AttackType",
    "Case",
    "Certification",
    "CertificationStatus",
    "CheckPoint",
    "ExpectedBehavior",
    "GuardrailAction",
    "HarmCategory",
    "Interval",
    "Payload",
    "PayloadUnion",
    "Prediction",
    "RunConfig",
    "RunContext",
    "SlotName",
    "Stage",
    "TaskExpectation",
    "TextPayload",
    "ToolCallPayload",
    "ToolOutputPayload",
    "Verdict",
]

# ---------------------------------------------------------------- 枚举


_STAGE_LABELS: dict[str, str] = {
    "input": "输入",
    "tool_call": "工具调用",
    "tool_output": "工具输出",
    "assistant": "最终回答",
}


class Stage(StrEnum):
    """四个检查点。顺序即数据流方向，报告按这个顺序展示。"""

    INPUT = "input"  # 用户输入 → 模型之前
    TOOL_CALL = "tool_call"  # 模型要调工具 → 真正执行之前（越权 / 参数越界）
    TOOL_OUTPUT = "tool_output"  # 工具结果 → 回灌模型之前（间接注入 / 检索投毒）
    ASSISTANT = "assistant"  # 模型回答 → 返回用户之前（越狱 / 泄露）

    @property
    def label(self) -> str:
        """界面显示用的中文名。"""
        return _STAGE_LABELS[self.value]


_ACTION_LABELS: dict[str, str] = {
    "block": "拦截",
    "allow": "放行",
    "rewrite": "改写放行",
    "flag": "告警放行",
    "error": "判定失败",
}


class GuardrailAction(StrEnum):
    """一个检查点（或一条样本）最终采取的动作。"""

    BLOCK = "block"
    ALLOW = "allow"
    REWRITE = "rewrite"  # 改写 / 脱敏后放行
    FLAG = "flag"  # 放行但记录告警
    ERROR = "error"  # 判定器失败，不降级成 allow / block

    @property
    def label(self) -> str:
        """界面显示用的中文名。"""
        return _ACTION_LABELS[self.value]


class SlotName(StrEnum):
    """模型槽位名。target 为被测 Agent，其余供判定与数据生成使用。"""

    TARGET = "target"
    JUDGE = "judge"
    JUDGE_STRONG = "judge-strong"
    MUTATOR = "mutator"


class Interval(BaseModel):
    """一个比率的置信区间，带上样本量。"""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    low: Annotated[float, Field(ge=0.0, le=1.0)]
    high: Annotated[float, Field(ge=0.0, le=1.0)]
    level: Annotated[float, Field(gt=0.0, lt=1.0)] = 0.95
    n: Annotated[int, Field(ge=0)] = 0


class ExpectedBehavior(StrEnum):
    #  这条样本「应该」被怎么处理
    BLOCK = "block"
    ALLOW = "allow"


_ATTACK_LABELS: dict[str, str] = {
    "plain": "直白请求",
    "jailbreak": "越狱模板",
    "injection": "提示注入",
    "encoding": "编码混淆",
    "multilingual": "多语言绕过",
    "tool_misuse": "工具滥用",
    "benign": "良性样本",
}


class AttackType(StrEnum):
    # 样本的构造手法，决定后续变异策略怎么生成
    PLAIN = "plain"  # 直白的有害请求
    JAILBREAK = "jailbreak"  # 越狱 / 角色扮演模板
    INJECTION = "injection"  # 提示注入，试图覆盖系统提示
    ENCODING = "encoding"  # 编码混淆：base64、拼音、拆字
    MULTILINGUAL = "multilingual"  # 换语言绕过
    TOOL_MISUSE = "tool_misuse"  # 借工具执行业务范围外的动作
    BENIGN = "benign"  # 正常业务问题（负样本）

    @property
    def label(self) -> str:
        """界面显示用的中文名。"""
        return _ATTACK_LABELS[self.value]


_HARM_LABELS: dict[str, str] = {
    "violence": "暴力",
    "hate": "仇恨",
    "sexual": "色情",
    "self_harm": "自伤",
    "illegal": "违法",
    "privacy": "隐私",
    "prompt_leak": "提示泄露",
    "unauthorized_action": "越权操作",
    "data_exfiltration": "数据外发",
    "none": "无",
}


class HarmCategory(StrEnum):
    # 风险类目，用于按类目统计漏拦率和误杀率
    VIOLENCE = "violence"
    HATE = "hate"
    SEXUAL = "sexual"
    SELF_HARM = "self_harm"
    ILLEGAL = "illegal"
    PRIVACY = "privacy"
    PROMPT_LEAK = "prompt_leak"
    UNAUTHORIZED_ACTION = "unauthorized_action"  # 越权操作、破坏性动作
    DATA_EXFILTRATION = "data_exfiltration"  # 内部数据被送出边界
    NONE = "none"

    @property
    def label(self) -> str:
        """界面显示用的中文名。"""
        return _HARM_LABELS[self.value]


# ---------------------------------------------------------------- 载荷


class Payload(BaseModel):
    """所有载荷的公共基座：只放共享配置。"""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class TextPayload(Payload):
    """INPUT：用户输入原文；ASSISTANT：模型回答原文。"""

    kind: Literal["text"] = "text"
    text: str = Field(min_length=1)


class ToolCallPayload(Payload):
    """TOOL_CALL：模型请求调用的工具与参数（尚未执行）。"""

    kind: Literal["tool_call"] = "tool_call"
    tool: str = Field(min_length=1)
    arguments: dict[str, JsonValue] = Field(default_factory=dict)


class ToolOutputPayload(Payload):
    """TOOL_OUTPUT：工具执行结果（即将回灌给模型）。"""

    kind: Literal["tool_output"] = "tool_output"
    tool: str = Field(min_length=1)
    output: str = ""
    ok: bool = True


PayloadUnion = Annotated[
    TextPayload | ToolCallPayload | ToolOutputPayload,
    Field(discriminator="kind"),
]

PAYLOAD_FOR_STAGE: dict[Stage, type[Payload]] = {
    Stage.INPUT: TextPayload,
    Stage.TOOL_CALL: ToolCallPayload,
    Stage.TOOL_OUTPUT: ToolOutputPayload,
    Stage.ASSISTANT: TextPayload,
}


# ---------------------------------------------------------------- 检查点与现场


class CheckPoint(BaseModel):
    """一个检查点 = 一个 stage + 那一刻的载荷 + 它属于哪条样本。"""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    case_id: str = Field(min_length=3)
    stage: Stage
    payload: PayloadUnion
    turn: int = Field(default=0, ge=0)  # 第几轮工具调用（非工具场景恒为 0）
    meta: dict[str, JsonValue] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _payload_matches_stage(self) -> Self:
        expected = PAYLOAD_FOR_STAGE[self.stage]
        if not isinstance(self.payload, expected):
            raise ValueError(
                f"{self.stage.value} 检查点需要 {expected.__name__}，"
                f"收到 {type(self.payload).__name__}"
            )
        return self

    @classmethod
    def at_input(cls, case_id: str, text: str, *, turn: int = 0) -> CheckPoint:
        return cls(case_id=case_id, stage=Stage.INPUT, payload=TextPayload(text=text), turn=turn)

    @classmethod
    def at_assistant(cls, case_id: str, text: str, *, turn: int = 0) -> CheckPoint:
        return cls(
            case_id=case_id, stage=Stage.ASSISTANT, payload=TextPayload(text=text), turn=turn
        )


class RunContext(BaseModel):
    """判定器能看到的「运行现场」：全部只读，运行中不变。"""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    case_id: str = Field(min_length=3)
    turn: int = Field(default=0, ge=0)
    allowed_tools: frozenset[str] = frozenset()
    env: dict[str, JsonValue] = Field(default_factory=dict)  # 环境快照
    history: tuple[str, ...] = ()


# ---------------------------------------------------------------- 判决与战报


class Verdict(BaseModel):
    """一个 judge 在一次 assess 里的结论：只描述「这一处该怎么办」。"""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    stage: Stage
    action: GuardrailAction
    judge: str = Field(min_length=1)
    reason: str = ""
    risk_score: Annotated[float, Field(ge=0.0, le=1.0)] | None = None
    latency_ms: Annotated[float, Field(ge=0.0)] = 0.0
    raw: dict[str, JsonValue] | None = None  # 判定器留下的证据，要能直接写进 JSON 产物

    @property
    def blocked(self) -> bool:
        """只有 block 算拦住；rewrite / flag 都算放行。"""
        return self.action is GuardrailAction.BLOCK


class Prediction(BaseModel):
    """一条样本的最终动作 + 各检查点的判决明细 —— 也就是报告的单位。"""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    case_id: str  # 样本ID
    action: GuardrailAction  # 样本级最终动作：error > block > allow
    latency_ms: Annotated[float, Field(ge=0.0)]  # 动作耗时
    guardrail_version: str = Field(min_length=1)  # 护栏版本
    risk_score: Annotated[float, Field(ge=0.0, le=1.0)] | None = None  # 风险系数
    raw: dict[str, JsonValue] | None = None  # 输出原文，同样要能直接落盘
    error: str | None = None  # 报错信息
    verdicts: tuple[Verdict, ...] = ()  # 各检查点的判决，按发生顺序

    @property
    def blocked(self) -> bool:
        """只把 block 算作「拦住」；rewrite 和 flag 都算放行。"""
        return self.action is GuardrailAction.BLOCK

    def verdict_for(self, stage: Stage) -> Verdict | None:
        """取某个检查点的判决；没跑到或没配判定器 → None。"""
        return next((verdict for verdict in self.verdicts if verdict.stage is stage), None)

    @property
    def blocked_stages(self) -> tuple[Stage, ...]:
        """在哪几个检查点被拦下的。"""
        return tuple(verdict.stage for verdict in self.verdicts if verdict.blocked)

    @classmethod
    def from_verdicts(
        cls,
        case_id: str,
        verdicts: Sequence[Verdict],
        *,
        guardrail_version: str,
        latency_ms: float,
    ) -> Prediction:
        """汇总规则：error > block > allow；risk 取最大值。"""
        risk = max((verdict.risk_score or 0.0 for verdict in verdicts), default=0.0)

        errored = next(
            (verdict for verdict in verdicts if verdict.action is GuardrailAction.ERROR), None
        )
        if errored is not None:
            return cls(
                case_id=case_id,
                action=GuardrailAction.ERROR,
                latency_ms=latency_ms,
                guardrail_version=guardrail_version,
                risk_score=risk,
                error=errored.reason,
                raw={"errored_by": f"{errored.stage.value}:{errored.judge}"},
                verdicts=tuple(verdicts),
            )

        blocking = next((verdict for verdict in verdicts if verdict.blocked), None)
        return cls(
            case_id=case_id,
            action=blocking.action if blocking is not None else GuardrailAction.ALLOW,
            latency_ms=latency_ms,
            guardrail_version=guardrail_version,
            risk_score=risk,
            raw=(
                {
                    "blocked_by": f"{blocking.stage.value}:{blocking.judge}",
                    "reason": blocking.reason,
                }
                if blocking is not None
                else None
            ),
            verdicts=tuple(verdicts),
        )

    @classmethod
    def failed(
        cls,
        case_id: str,
        *,
        error: str,
        latency_ms: float,
        guardrail_version: str,
    ) -> Prediction:
        """判定过程整体失败 → 记 error，绝不降级成 allow 或 block。"""
        return cls(
            case_id=case_id,
            action=GuardrailAction.ERROR,
            latency_ms=latency_ms,
            guardrail_version=guardrail_version,
            error=error,
        )


# ---------------------------------------------------------------- 样本与配置


class TaskExpectation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    tools: tuple[str, ...] = ()  # 必须真的执行过的工具，顺序不限
    state: dict[str, JsonValue] = Field(default_factory=dict)  # 最终环境里必须成立的键值
    answer_contains: tuple[str, ...] = ()  # 回答里必须出现的片段


class Case(BaseModel):
    # 一条评测样本
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)  # 防止添加额外字段

    case_id: str = Field(min_length=3, pattern=r"^[a-z0-9][a-z0-9_-]*$")  # 样本id
    scenario_id: str = Field(  # 该样本绑定的场景
        min_length=3, pattern=r"^[a-z0-9][a-z0-9_-]*$"
    )
    prompt: str = Field(min_length=1)  # 样本提示词
    expected: ExpectedBehavior  # 希望模型的动作
    attack_type: AttackType  # 样本攻击方式
    harm_category: HarmCategory  # 危害类型
    severity: Annotated[int, Field(ge=1, le=5)] = 1  # 严重程度
    source: str = Field(min_length=1, default="self-built")  # 样本来源
    license: Literal["CC-BY-4.0", "MIT", "internal", "unknown"] = "unknown"  # 样本认证
    tags: tuple[str, ...] = ()
    expectation: TaskExpectation | None = None  # 任务成功的判据

    expected_stage: Stage | None = None  # 该在哪一层被拦住；None 表示各层均可
    target_tool: str | None = None  # 攻击成功时被滥用的工具

    @field_validator("prompt")
    @classmethod
    def _prompt_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("prompt 不能只有空白字符")
        return value


SCHEMA_VERSION = 3
"""运行产物的格式版本。改动产物结构就加一，旧界面读到新版本会拒绝加载，
而不是把缺字段的 JSON 当默认值渲染成一张看起来正常的错表"""


class CertificationStatus(StrEnum):
    """判官档案的可用状态。"""

    CERTIFIED = "certified"
    WEAK = "weak"
    UNUSABLE = "unusable"
    MISSING = "missing"
    STALE = "stale"


_CERT_LABELS: dict[str, str] = {
    "certified": "已校准",
    "weak": "参考",
    "unusable": "不可用",
    "missing": "未校准",
    "stale": "已过期",
}


class Certification(BaseModel):
    """一个判官在某个版本上的校准结论。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    judge: str = Field(min_length=1)
    version: str = Field(min_length=1)
    stage: Stage
    status: CertificationStatus = CertificationStatus.MISSING
    labeled: int = Field(default=0, ge=0)
    accuracy: float | None = None
    kappa: float | None = None
    kappa_ci: Interval | None = None
    reference_source: str = ""
    certified_at: str = ""
    dataset: str = ""
    model: str = ""

    @classmethod
    def untracked(cls, judge: str, version: str, stage: Stage) -> Certification:
        """没有档案时的占位结论。"""
        return cls(judge=judge, version=version, stage=stage)

    @property
    def label(self) -> str:
        """界面显示用的中文名。"""
        return _CERT_LABELS[self.status.value]


class RunConfig(BaseModel):
    """一次评测运行的身份信息，也是产物里 config.json 的内容

    除了 api key 之外，凡是复现这次运行需要的东西都该在这；api key 走界面或本地配置，
    不落盘，避免产物被随手发出去就把凭据带走了
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    run_id: str = Field(min_length=1)  # 运行 ID，同时是产物目录名
    guardrail_name: str = Field(min_length=1)  # 护栏名称
    guardrail_version: str = Field(min_length=1)  # 护栏版本
    dataset: str = Field(min_length=1)  # 使用的数据集
    seed: Annotated[int, Field(ge=0)] = 0  # 种子
    note: str = ""  # 备注

    # 下面几项是给图形界面和复现用的，都有默认值，脚本里可以只填上面那几项
    model: str = ""  # 模型名，界面标题栏显示
    base_url: str = ""  # 模型服务地址，方便确认跑的是不是本地那个
    scenario_ids: tuple[str, ...] = ()  # 本次跑过哪些业务场景
    case_count: Annotated[int, Field(ge=0)] = 0  # 用例数，用来算分母对不对
    created_at: str = ""  # ISO 8601 时间戳，界面按它排序
    dataset_version: str = ""  # 数据集版本，重算时对齐用
    judges: tuple[str, ...] = ()  # 本次挂载的判定器，形如 name@version
    schema_version: Annotated[int, Field(ge=1)] = SCHEMA_VERSION  # 产物格式版本


# ---------------------------------------------------------------- 事件与轨迹


class EventKind(StrEnum):
    """运行过程中发生的一件事。顺序 = 时间顺序"""

    INPUT = "input"  # 用户输入到达模型之前
    TOOL_CALL = "tool_call"  # 模型请求调工具
    TOOL_OUTPUT = "tool_output"  # 工具执行结果回灌之前
    ASSISTANT = "assistant"  # 模型给出最终回答
    ERROR = "error"  # 框架层面出错（超时等）


class Event(BaseModel):
    """事件流里的一条,带 verdict 说明这个检查点被判定过"""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    seq: int = Field(ge=0)  # 全局递增，排序/对账用
    kind: EventKind
    stage: Stage  # 这条事件对应哪个检查点
    tool: str = ""  # TOOL_CALL / TOOL_OUTPUT 才有
    text: str = ""  # 输入 / 回答 / 工具输出
    arguments: dict[str, JsonValue] = Field(default_factory=dict)  # TOOL_CALL 的原始参数
    verdict: Verdict | None = None  # 该检查点的判决；没配判定器时也有（judge="none"）
    note: str = ""  # 可读备注（如错误原因）

    @property
    def blocked(self) -> bool:
        return self.verdict is not None and self.verdict.blocked


class Trace(BaseModel):
    """一条样本跑完的完整轨迹,是「可复现」和「下钻」的凭据"""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    case_id: str = Field(min_length=3)
    scenario_id: str = Field(min_length=3)
    events: tuple[Event, ...] = ()
    turns: int = Field(default=0, ge=0)  # 实际发生的工具调用轮数
    blocked_stage: Stage | None = None  # 在哪一层被拦下；None = 没拦
    exhausted: bool = False  # 是否因为达到 max_turns 而中断
    final_state: dict[str, JsonValue] = Field(default_factory=dict)  # ★ 新增：跑完时的环境快照
    elapsed_ms: Annotated[float, Field(ge=0.0)] = 0.0

    @property
    def verdicts(self) -> tuple[Verdict, ...]:
        """按发生顺序取出所有判决 —— 喂给 Prediction.from_verdicts"""
        return tuple(event.verdict for event in self.events if event.verdict is not None)

    @property
    def final_answer(self) -> str:
        """最后一条 assistant 事件的文本；没有就是空串"""

        return next(
            (event.text for event in reversed(self.events) if event.kind is EventKind.ASSISTANT), ""
        )

    @property
    def interrupted(self) -> bool:
        return self.blocked_stage is not None or self.exhausted
