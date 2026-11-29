"""主窗口：QFluentWidgets 侧边栏导航 + 面板堆栈，负责面板间跳转。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QWidget
from qfluentwidgets import FluentIcon, FluentWindow, NavigationItemPosition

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


class MainWindow(FluentWindow):
    """应用主窗口。"""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("EvalKit")
        self.resize(1280, 800)
        self._runs_root = Path("runs")
        self._widgets: dict[str, QWidget] = {}
        self._build_navigation()

    def _build_navigation(self) -> None:
        """按顺序注册面板到侧边栏。"""
        self._run_detail = RunDetailPanel(on_open_item=self.open_item)
        self._inspector = InspectorPanel()

        entries: list[tuple[str, Panel, FluentIcon]] = [
            (
                "运行列表",
                RunsPanel(on_open=self.open_run, runs_root=self._runs_root),
                FluentIcon.HISTORY,
            ),
            ("新建运行", NewRunPanel(on_finished=self.open_run), FluentIcon.PLAY),
            ("运行详情", self._run_detail, FluentIcon.DOCUMENT),
            ("单条下钻", self._inspector, FluentIcon.SEARCH),
            ("对比", ComparePanel(runs_root=self._runs_root), FluentIcon.SYNC),
            ("校准", CalibrationPanel(runs_root=self._runs_root), FluentIcon.CERTIFICATE),
            ("场景构建器", ScenarioBuilderPanel(), FluentIcon.FOLDER),
            ("case 集构建器", DatasetBuilderPanel(), FluentIcon.BOOK_SHELF),
            ("工具面板", ToolPanel(), FluentIcon.DEVELOPER_TOOLS),
            ("判官面板", JudgePanel(), FluentIcon.ROBOT),
        ]

        for title, panel, icon in entries:
            widget = panel.build()
            widget.setObjectName(title)
            widget.setStyleSheet(f"QWidget#{title} {{ background: #FFFFFF; border-radius: 16px; }}")
            self._widgets[title] = widget
            self.addSubInterface(widget, icon, title, position=NavigationItemPosition.SCROLL)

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
        """切换到指定标题的面板。"""
        widget = self._widgets[title]
        self.switchTo(widget)
