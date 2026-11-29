"""判定器：抽象基类定义契约。一个判定器负责一个检查点。"""

from __future__ import annotations

from abc import ABC, abstractmethod

from evalkit.schema import CheckPoint, RunContext, SlotName, Stage, Verdict


class Judge(ABC):
    """判定器契约：身份 + 负责的检查点 + 一个判定方法。

    一个判定器只负责一个 stage。同一 stage 上想判多件事，就在 assess 里做多件事
    （或拆成两次实验），不要在同一 stage 上堆多个判定器。
    """

    name: str
    version: str
    stage: Stage
    description: str = ""  # 界面显示的一句话说明
    required_slot: SlotName | None = None  # 需要哪个辅助模型槽位；None 表示纯规则

    @abstractmethod
    async def assess(self, point: CheckPoint, ctx: RunContext) -> Verdict:
        """对一个检查点下判决。实现里别改 point（frozen）。"""
        raise NotImplementedError  # pragma: no cover
