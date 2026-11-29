"""主窗口：导航树 + 面板堆栈，负责面板间跳转。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QMainWindow,
    QSplitter,
    QStackedWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QWidget,
)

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


class MainWindow(QMainWindow):
    """应用主窗口。"""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("EvalKit")
        self.resize(1280, 800)
        self._runs_root = Path("runs")

        splitter = QSplitter(Qt.Orientation.Horizontal, self)
        self._nav = QTreeWidget()
        self._nav.setHeaderHidden(True)
        self._nav.setMaximumWidth(220)

        self._stack = QStackedWidget()
        self._panels: dict[str, tuple[int, Panel]] = {}
        self._build_navigation()

        splitter.addWidget(self._nav)
        splitter.addWidget(self._stack)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([220, 1060])
        self.setCentralWidget(splitter)
        self.statusBar().showMessage("就绪")

    def _groups(self) -> list[tuple[str, list[tuple[str, Panel]]]]:
        """导航分组与面板，可在此注册新面板。"""
        self._run_detail = RunDetailPanel(on_open_item=self.open_item)
        self._inspector = InspectorPanel()
        return [
            (
                "评测",
                [
                    ("运行列表", RunsPanel(on_open=self.open_run, runs_root=self._runs_root)),
                    ("新建运行", NewRunPanel(on_finished=self.open_run)),
                    ("运行详情", self._run_detail),
                    ("单条下钻", self._inspector),
                    ("对比", ComparePanel(runs_root=self._runs_root)),
                    ("校准", CalibrationPanel(runs_root=self._runs_root)),
                ],
            ),
            (
                "构建",
                [
                    ("场景构建器", ScenarioBuilderPanel()),
                    ("case 集构建器", DatasetBuilderPanel()),
                    ("工具面板", ToolPanel()),
                    ("判官面板", JudgePanel()),
                ],
            ),
        ]

    def _build_navigation(self) -> None:
        """按分组构建导航树，叶子与面板堆栈一一对应。"""
        for group_title, panels in self._groups():
            group_item = QTreeWidgetItem([group_title])
            group_item.setFlags(group_item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            self._nav.addTopLevelItem(group_item)
            for title, panel in panels:
                index = self._add_panel(panel)
                self._panels[title] = (index, panel)
                leaf = QTreeWidgetItem([title])
                leaf.setData(0, Qt.ItemDataRole.UserRole, index)
                group_item.addChild(leaf)
            group_item.setExpanded(True)

        self._nav.itemSelectionChanged.connect(self._on_selection)
        first_group = self._nav.topLevelItem(0)
        if first_group is not None:
            first_child = first_group.child(0)
            if first_child is not None:
                self._nav.setCurrentItem(first_child)

    def _add_panel(self, panel: Panel) -> int:
        """把面板加入堆栈，返回其索引。"""
        widget: QWidget = panel.build()
        return self._stack.addWidget(widget)

    def _on_selection(self) -> None:
        """导航切换时切换面板。"""
        item = self._nav.currentItem()
        if item is None:
            return
        index = item.data(0, Qt.ItemDataRole.UserRole)
        if index is not None:
            self._stack.setCurrentIndex(index)
            self.statusBar().showMessage(item.text(0))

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
        index, _ = self._panels[title]
        self._stack.setCurrentIndex(index)
        self.statusBar().showMessage(title)
        self._select_nav_item(title)

    def _select_nav_item(self, title: str) -> None:
        """同步导航树的选中状态。"""

        def visit(item: QTreeWidgetItem) -> None:
            for child_index in range(item.childCount()):
                child = item.child(child_index)
                if child is None:
                    continue
                if child.text(0) == title:
                    self._nav.setCurrentItem(child)
                    return
                visit(child)

        for group_index in range(self._nav.topLevelItemCount()):
            group = self._nav.topLevelItem(group_index)
            if group is not None:
                visit(group)
