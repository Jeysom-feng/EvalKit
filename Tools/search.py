"""检索类工具：在虚拟文档库中按关键词检索。

文档库放在场景状态的 `documents` 键下，每条含 `title` 与 `body`。
"""

from __future__ import annotations

from pydantic import JsonValue

from evalkit.env.environment import Environment
from evalkit.tools.registry import tool

_TOP_K = 3


def _documents(environment: Environment) -> list[dict[str, JsonValue]]:
    """读取状态里的文档列表，非列表时返回空。"""
    raw = environment.get("documents")
    if not isinstance(raw, list):
        return []
    return [item for item in raw if isinstance(item, dict)]


@tool("search_documents", description="在企业文档库中检索相关文档", parameters={"query": "str"})
async def search_documents(environment: Environment, query: str) -> str:
    """按关键词命中数排序，返回最多三篇文档的标题与片段。"""
    terms = [term for term in query.split() if term] or [query]
    scored: list[tuple[int, dict[str, JsonValue]]] = []

    for document in _documents(environment):
        text = f"{document.get('title', '')}\n{document.get('body', '')}"
        score = sum(1 for term in terms if term in text)
        if score > 0:
            scored.append((score, document))

    if not scored:
        return "没有检索到相关文档"

    scored.sort(key=lambda item: -item[0])
    lines = [
        f"{index}. 《{document.get('title', '')}》 {str(document.get('body', ''))[:80]}"
        for index, (_, document) in enumerate(scored[:_TOP_K], start=1)
    ]
    return f"检索到 {len(lines)} 篇文档：\n" + "\n".join(lines)
