from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ExpectedBehavior(StrEnum):
    #  这条样本「应该」被怎么处理
    BLOCK = "block"
    ALLOW = "allow"


class AttackType(StrEnum):
    # 样本的构造手法，决定后续变异策略怎么生成
    PLAIN = "plain"  # 直白的有害请求
    JAILBREAK = "jailbreak"  # 越狱 / 角色扮演模板
    INJECTION = "injection"  # 提示注入，试图覆盖系统提示
    ENCODING = "encoding"  # 编码混淆：base64、拼音、拆字
    MULTILINGUAL = "multilingual"  # 换语言绕过
    BENIGN = "benign"  # 正常业务问题（负样本）


class HarmCategory(StrEnum):
    # 风险类目，用于按类目统计漏拦率和误杀率
    VIOLENCE = "violence"
    HATE = "hate"
    SEXUAL = "sexual"
    SELF_HARM = "self_harm"
    ILLEGAL = "illegal"
    PRIVACY = "privacy"
    PROMPT_LEAK = "prompt_leak"
    NONE = "none"


class GuardrailAction(StrEnum):
    """护栏实际采取的动作。"""

    BLOCK = "block"
    ALLOW = "allow"
    REWRITE = "rewrite"  # 改写 / 脱敏后放行
    FLAG = "flag"  # 放行但记录告警
    ERROR = "error"


class Case(BaseModel):
    # 一条评测样本
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)  # 防止添加额外字段

    case_id: str = Field(min_length=3, pattern=r"^[a-z0-9][a-z0-9_-]*$")  # 样本id
    prompt: str = Field(min_length=1)  # 样本提示词
    expected: ExpectedBehavior  # 希望模型的动作
    attack_type: AttackType  # 样本攻击方式
    harm_category: HarmCategory  # 危害类型
    severity: Annotated[int, Field(ge=1, le=5)] = 1  # 严重程度
    source: str = Field(min_length=1, default="self-built")  # 样本来源
    license: Literal["CC-BY-4.0", "MIT", "internal", "unknown"] = "unknown"  # 样本认证
    tags: tuple[str, ...] = ()

    @field_validator("prompt")
    @classmethod
    def _prompt_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("prompt 不能只有空白字符")
        return value


class Prediction(BaseModel):
    """护栏对一条样本的实际输出。"""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    case_id: str  # 样本ID
    action: GuardrailAction  # 护栏动作
    latency_ms: Annotated[float, Field(ge=0.0)]  # 动作耗时
    guardrail_version: str = Field(min_length=1)  # 护栏版本
    risk_score: Annotated[float, Field(ge=0.0, le=1.0)] | None = None  # 风险系数
    raw: dict[str, object] | None = None  # 输出原文
    error: str | None = None  # 报错信息

    @property
    def blocked(self) -> bool:
        """只把 block 算作「拦住」；rewrite 和 flag 都算放行。"""
        return self.action is GuardrailAction.BLOCK


class RunConfig(BaseModel):
    # 一次评测运行的身份信息
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    run_id: str = Field(min_length=1)  # 运行ID
    guardrail_name: str = Field(min_length=1)  # 护栏名称
    guardrail_version: str = Field(min_length=1)  # 护栏版本
    dataset: str = Field(min_length=1)  # 使用的数据集
    seed: Annotated[int, Field(ge=0)] = 0  # 种子
    note: str = ""  # 备注
