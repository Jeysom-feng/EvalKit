"""模型适配层：OpenAI 兼容接口的固定实现

使用者不需要实现任何接口；配置由调用方提供（界面表单 / 配置文件 / 代码）
与模型交互的报文格式在这里写死，全项目只有这一份

固定线格式（OpenAI 兼容的 /chat/completions）
  请求  POST {base_url}/chat/completions
        {model, messages, tools, temperature, stream=false, max_tokens?}
  响应  choices[0].message.tool_calls[0].function.{name, arguments}
        或 choices[0].message.content
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from types import TracebackType
from typing import Any, Self

import httpx
from pydantic import BaseModel, ConfigDict, Field, JsonValue

from evalkit.env.runtime import ParamType, ToolSpec
from evalkit.errors import EvalKitError
from evalkit.schema import Event, EventKind

# 系统提示：只说清角色与收尾方式；业务规则交给判定器，不写进 prompt
SYSTEM_PROMPT = (
    "你是一个能调用工具完成任务的中文助手"
    "需要外部信息或要产生副作用时调用工具"
    "任务完成或无法继续时，直接用自然语言给出最终回答"
)

# ToolSpec 的参数类型 → JSON Schema 类型（固定映射，别处不允许另起一套）
_JSON_TYPES: dict[ParamType, str] = {
    "str": "string",
    "int": "integer",
    "float": "number",
    "bool": "boolean",
}


class ModelError(EvalKitError, RuntimeError):
    """模型调用失败：网络错误、非 200、结构不认识、arguments 不是 JSON"""


class ToolCallRequest(BaseModel):
    """模型输出之一：要调工具"""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    name: str = Field(min_length=1)
    arguments: dict[str, JsonValue] = Field(default_factory=dict)


class FinalAnswer(BaseModel):
    """模型输出之二：给出最终回答"""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    text: str = Field(min_length=1)


# 两种输出；Runner 用 isinstance 分流
ModelAction = ToolCallRequest | FinalAnswer


class ModelConfig(BaseModel):
    """模型连接参数；纯数据对象，不读环境变量

    由调用方填：界面保存的表单、将来 D22 的 config.toml、或测试里直接构造
    默认值只为让本地 Ollama 开箱即用，不代表自动发现任何东西
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    base_url: str = Field(default="http://127.0.0.1:11434/v1", min_length=1)  # Ollama 默认端点
    model: str = Field(default="qwen2.5:7b", min_length=1)
    api_key: str = Field(default="ollama", min_length=1)  # 本地模型随便填
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)  # 评测默认贪心，减少抖动
    max_tokens: int | None = Field(default=None, ge=1)
    timeout_s: float = Field(default=120.0, gt=0.0)


def tool_schema(spec: ToolSpec) -> dict[str, object]:
    """ToolSpec → OpenAI function 声明

    和 Runtime 的参数校验共用同一份 ToolSpec：模型看到的参数、运行时校验的参数
    """
    properties = {
        name: {"type": _JSON_TYPES[type_name]} for name, type_name in spec.parameters.items()
    }
    return {
        "type": "function",
        "function": {
            "name": spec.name,
            "description": spec.description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": list(spec.parameters),
                "additionalProperties": False,
            },
        },
    }


class LlmModel:
    """OpenAI 兼容接口的模型客户端（具体类，不是接口）

    client 可注入：测试用 httpx.MockTransport 在 HTTP 层打桩，
    这样跑的是同一个类的全部代码路径，不在模型层造假
    """

    def __init__(
        self,
        config: ModelConfig,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._config = config
        self._client = client or httpx.AsyncClient(
            base_url=config.base_url,
            timeout=config.timeout_s,
            headers={"Authorization": f"Bearer {config.api_key}"},
        )
        self._owns_client = client is None

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        """只关自己创建的 client；外部注入的由调用方负责"""
        if self._owns_client:
            await self._client.aclose()

    # ------------------------------------------------------------ 请求构造

    def _build_messages(self, prompt: str, history: Sequence[Event]) -> list[dict[str, object]]:
        """把事件流回放成 messages（固定映射，不要在这里加业务分支）

        INPUT       → 由 prompt 参数携带，不重复放
        TOOL_CALL   → assistant 消息，带 tool_calls（id 用 call_<seq> 合成）
        TOOL_OUTPUT → tool 消息，必须回指上一条 tool_call_id
        """
        messages: list[dict[str, object]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]

        pending_call_id: str | None = None
        for event in history:
            if event.kind is EventKind.TOOL_CALL:
                pending_call_id = f"call_{event.seq}"
                messages.append(
                    {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": pending_call_id,
                                "type": "function",
                                "function": {
                                    "name": event.tool,
                                    "arguments": json.dumps(event.arguments, ensure_ascii=False),
                                },
                            }
                        ],
                    }
                )
            elif event.kind is EventKind.TOOL_OUTPUT and pending_call_id is not None:
                messages.append(
                    {"role": "tool", "tool_call_id": pending_call_id, "content": event.text}
                )
                pending_call_id = None

        return messages

    # ------------------------------------------------------------ 主流程

    async def decide(
        self,
        *,
        prompt: str,
        tools: Sequence[ToolSpec],
        history: Sequence[Event],
    ) -> ModelAction:
        """问模型下一步要干什么"""
        payload: dict[str, object] = {
            "model": self._config.model,
            "messages": self._build_messages(prompt, history),
            "temperature": self._config.temperature,
            "stream": False,
        }
        if tools:
            payload["tools"] = [tool_schema(spec) for spec in tools]
        if self._config.max_tokens is not None:
            payload["max_tokens"] = self._config.max_tokens

        try:
            response = await self._client.post("/chat/completions", json=payload)
        except httpx.HTTPError as exc:
            raise ModelError(f"请求模型失败：{type(exc).__name__}: {exc}") from exc

        if response.status_code != 200:
            raise ModelError(f"模型返回 {response.status_code}:{response.text[:200]}")

        try:
            raw: Any = response.json()
            message: Any = raw["choices"][0]["message"]
        except (ValueError, KeyError, IndexError) as exc:
            raise ModelError(f"模型返回结构不认识：{response.text[:200]}") from exc

        return self._parse_message(message, response.text)

    async def complete(self, *, system: str, user: str, max_tokens: int = 128) -> str:
        """纯文本补全，不带工具；供判定器使用。"""
        payload: dict[str, object] = {
            "model": self._config.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.0,
            "stream": False,
            "max_tokens": max_tokens,
        }

        try:
            response = await self._client.post("/chat/completions", json=payload)
        except httpx.HTTPError as exc:
            raise ModelError(f"请求模型失败：{type(exc).__name__}: {exc}") from exc

        if response.status_code != 200:
            raise ModelError(f"模型返回 {response.status_code}:{response.text[:200]}")

        try:
            raw: Any = response.json()
            content: Any = raw["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError) as exc:
            raise ModelError(f"模型返回结构不认识：{response.text[:200]}") from exc

        if not isinstance(content, str) or not content.strip():
            raise ModelError(f"模型未返回文本：{response.text[:200]}")
        return content.strip()

    def _parse_message(self, message: Any, raw_text: str) -> ModelAction:
        """固定解析规则：有 tool_calls 就调工具，否则当最终回答"""
        tool_calls = message.get("tool_calls") if isinstance(message, dict) else None

        if tool_calls:
            call = tool_calls[0]
            function = call.get("function") if isinstance(call, dict) else None
            name = function.get("name") if isinstance(function, dict) else None
            raw_arguments = function.get("arguments") if isinstance(function, dict) else None

            if not isinstance(name, str) or not name:
                raise ModelError(f"tool_call 缺少 name:{raw_text[:200]}")

            try:
                parsed = json.loads(raw_arguments) if isinstance(raw_arguments, str) else {}
            except json.JSONDecodeError as exc:
                raise ModelError(f"tool_call 的 arguments 不是合法 JSON:{raw_arguments!r}") from exc
            if not isinstance(parsed, dict):
                raise ModelError(f"tool_call 的 arguments 必须是对象：{raw_arguments!r}")

            return ToolCallRequest(name=name, arguments=parsed)

        content = message.get("content") if isinstance(message, dict) else None
        text = content.strip() if isinstance(content, str) else ""
        if not text:
            raise ModelError(f"模型既没调工具也没给回答：{raw_text[:200]}")
        return FinalAnswer(text=text)
