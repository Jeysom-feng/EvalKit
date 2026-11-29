"""面板抽象与注册。"""

from __future__ import annotations

from abc import ABC, abstractmethod

from PySide6.QtWidgets import QWidget


class Panel(ABC):
    """一个内容面板。导航里显示 title，build 返回内容控件。"""

    title: str
    icon: str = ""

    @abstractmethod
    def build(self) -> QWidget:
        """构建并返回面板控件。"""
