"""evalkit：从零手写的 LLM 评测工具箱。

后面 30 天会逐步填满这几个子模块：

- ``evalkit.data``     数据加载 / 校验 / 版本化
- ``evalkit.models``   统一推理层（多后端、重试、限流、并发）
- ``evalkit.scorers``  判分器（exact match / 程序化 / LLM-as-judge）
- ``evalkit.metrics``  指标与统计（准确率、方差、置信区间、ASR）
- ``evalkit.report``   报告（JSON / HTML）
"""

from __future__ import annotations

__version__ = "0.1.0"

__all__ = ["__version__"]
