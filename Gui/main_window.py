"""主窗口：柔光渐变底 + 左侧悬浮胶囊导航 + 顶部胶囊分段 + 页面堆栈。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import FluentIcon

from Gui import design_tokens as tokens
from Gui.panels.base import Panel
from Gui.panels.builders.dataset_builder import DatasetBuilderPanel
from Gui.panels.builders.judge_panel import JudgePanel
from Gui.panels.builders.scenario_builder import ScenarioBuilderPanel
from Gui.panels.builders.tool_panel import ToolPanel
from Gui.panels.calibration import CalibrationPanel
from Gui.panels.compare import ComparePanel
from Gui.panels.inspector import InspectorPanel
from Gui.panels.new_run import NewRunPanel
from Gui.panels.run_detail import RunDetailPanel
from Gui.panels.runs import RunsPanel

_SHELL_QSS = f"""
QWidget#PageRoot {{ background: {tokens.BG_GRADIENT}; }}
QFrame#FloatingNav {{
    background: rgba(255, 255, 255, 235);
    border: 1px solid rgba(255, 255, 255, 178);
    border-radius: {tokens.RADIUS_XL}px;
}}
QPushButton#NavItem {{
    background: transparent;
    border: 0;
    border-radius: {tokens.RADIUS_MD}px;
    padding: 0;
}}
QPushButton#NavItem:hover {{ background: {tokens.FILL_SOFT}; }}
QPushButton#NavItem[active="true"] {{
    background: #FFFFFF;
    border: 1px solid {tokens.LINE};
}}
QFrame#Segmented {{
    background: rgba(255, 255, 255, 200);
    border: 1px solid rgba(255, 255, 255, 178);
    border-radius: {tokens.RADIUS_PILL}px;
}}
QPushButton#SegItem {{
    background: transparent;
    border: 0;
    border-radius: {tokens.RADIUS_PILL}px;
    padding: 8px 20px;
    color: {tokens.TEXT_3};
    font-size: {tokens.FONT_SIZE_BODY}px;
}}
QPushButton#SegItem:hover {{ color: {tokens.TEXT_1}; }}
QPushButton#SegItem[active="true"] {{
    background: {tokens.TEXT_1};
    color: #FFFFFF;
    font-weight: 600;
}}
QFrame#ContentCard {{
    background: {tokens.CARD_BG};
    border: 1px solid {tokens.CARD_BORDER};
    border-radius: {tokens.RADIUS_XL}px;
}}
"""

_GROUPS: dict[str, list[tuple[str, str, FluentIcon]]] = {
    "评测": [
        ("运行列表", "运行列表", FluentIcon.HISTORY),
        ("新建运行", "新建运行", FluentIcon.PLAY),
        ("运行详情", "运行详情", FluentIcon.DOCUMENT),
        ("单条下钻", "单条下钻", FluentIcon.SEARCH),
        ("对比", "对比", FluentIcon.SYNC),
        ("校准", "校准", FluentIcon.CERTIFICATE),
    ],
    "构建": [
        ("场景构建器", "场景构建器", FluentIcon.FOLDER),
        ("case 集构建器", "case 集构建器", FluentIcon.BOOK_SHELF),
        ("工具面板", "工具面板", FluentIcon.DEVELOPER_TOOLS),
        ("判官面板", "判官面板", FluentIcon.ROBOT),
    ],
}


class MainWindow(QMainWindow):
    """应用主窗口。"""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("EvalKit")
        self.resize(1360, 860)
        self._runs_root = Path("runs")
        self._widgets: dict[str, QWidget] = {}
        self._nav_buttons: dict[str, QPushButton] = {}
        self._seg_buttons: dict[str, QPushButton] = {}
        self._group = "评测"
        self._build()

    # ------------------------------------------------------------ 骨架

    def _build(self) -> None:
        self._run_detail = RunDetailPanel(on_open_item=self.open_item)
        self._inspector = InspectorPanel()

        root = QWidget()
        root.setObjectName("PageRoot")
        root.setStyleSheet(_SHELL_QSS)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(
            tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING
        )
        layout.setSpacing(tokens.CARD_GAP)

        layout.addWidget(self._build_nav())

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(tokens.CARD_GAP)
        right_layout.addWidget(self._build_segmented(), 0, Qt.AlignmentFlag.AlignLeft)

        self._stack = QStackedWidget()
        right_layout.addWidget(self._stack, 1)
        layout.addWidget(right, 1)

        self.setCentralWidget(root)
        self._register_panels()
        self._switch_group("评测")

    def _build_nav(self) -> QWidget:
        nav = QFrame()
        nav.setObjectName("FloatingNav")
        nav.setFixedWidth(64)
        tokens.soft_shadow(nav)
        self._nav_layout = QVBoxLayout(nav)
        self._nav_layout.setContentsMargins(8, 12, 8, 12)
        self._nav_layout.setSpacing(8)
        return nav

    def _build_segmented(self) -> QWidget:
        frame = QFrame()
        frame.setObjectName("Segmented")
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(4)
        for name in ("评测", "构建"):
            button = QPushButton(name)
            button.setObjectName("SegItem")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, group=name: self._switch_group(group))
            layout.addWidget(button)
            self._seg_buttons[name] = button
        return frame

    def _register_panels(self) -> None:
        panels: dict[str, Panel] = {
            "运行列表": RunsPanel(on_open=self.open_run, runs_root=self._runs_root),
            "新建运行": NewRunPanel(on_finished=self.open_run),
            "运行详情": self._run_detail,
            "单条下钻": self._inspector,
            "对比": ComparePanel(runs_root=self._runs_root),
            "校准": CalibrationPanel(runs_root=self._runs_root),
            "场景构建器": ScenarioBuilderPanel(),
            "case 集构建器": DatasetBuilderPanel(),
            "工具面板": ToolPanel(),
            "判官面板": JudgePanel(),
        }
        for _, entries in _GROUPS.items():
            for title, _, _ in entries:
                widget = panels[title].build()
                widget.setObjectName(title)
                widget.setStyleSheet(
                    f"QWidget#{title} {{ background: {tokens.CARD_BG};"
                    f" border: 1px solid {tokens.CARD_BORDER};"
                    f" border-radius: {tokens.RADIUS_XL}px; }}"
                )
                self._widgets[title] = widget
                self._stack.addWidget(widget)

    # ------------------------------------------------------------ 导航

    def _switch_group(self, group: str) -> None:
        self._group = group
        for name, button in self._seg_buttons.items():
            button.setProperty("active", "true" if name == group else "false")
            button.style().unpolish(button)
            button.style().polish(button)

        while self._nav_layout.count():
            item = self._nav_layout.takeAt(0)
            if item is not None:
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()

        self._nav_buttons.clear()
        for title, _, icon in _GROUPS[group]:
            button = QPushButton()
            button.setObjectName("NavItem")
            button.setFixedSize(40, 40)
            button.setIcon(icon.icon())
            button.setToolTip(title)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, name=title: self._show(name))
            self._nav_buttons[title] = button
            self._nav_layout.addWidget(button)
        self._nav_layout.addStretch(1)

        first = _GROUPS[group][0][0]
        self._show(first)

    def _mark_active(self, title: str) -> None:
        for name, button in self._nav_buttons.items():
            button.setProperty("active", "true" if name == title else "false")
            button.style().unpolish(button)
            button.style().polish(button)

    # ------------------------------------------------------------ 面板间跳转

    def open_run(self, run_id: str) -> None:
        """打开一次运行的详情。"""
        self._run_detail.load(self._runs_root, run_id)
        self._show("运行详情")

    def open_item(self, run_id: str, key: str) -> None:
        """打开单条样本的下钻。"""
        self._inspector.load(self._runs_root, run_id, key)
        self._show("单条下钻")

    def _show(self, title: str) -> None:
        widget = self._widgets[title]
        self._stack.setCurrentWidget(widget)
        self._mark_active(title)
