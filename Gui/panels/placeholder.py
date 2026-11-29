"""尚未实现的占位面板。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from Gui import design_tokens as tokens
from Gui.panels.base import Panel


class PlaceholderPanel(Panel):
    """占位：显示「开发中」，后续替换成真实面板。"""

    def __init__(self, title: str, key: str) -> None:
        self.title = title
        self._key = key
        self.icon = ""

    def build(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title = QLabel(self.title)
        title.setStyleSheet(f"font-size: 20px; color: {tokens.TEXT_3};")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        hint = QLabel("该面板将在后续版本中实现")
        hint.setStyleSheet(f"color: {tokens.TEXT_2};")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(title)
        layout.addWidget(hint)
        return widget
