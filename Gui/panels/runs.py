"""运行列表面板：列出全部运行，支持删除产物与打开详情。"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from evalkit.results import RunSummary
from Gui.panels.base import Panel
from Gui.services.loader import delete_run, load_runs

_COLUMNS = ("run_id", "时间", "模型", "判官", "数据集", "ASR", "误杀率", "F1", "状态")


def _fmt_rate(value: float | None) -> str:
    return "—" if value is None else f"{value:.1%}"


class RunsPanel(Panel):
    """运行列表。"""

    title = "运行列表"
    icon = "▸"

    def __init__(self, on_open: Callable[[str], None], runs_root: Path = Path("runs")) -> None:
        self._on_open = on_open
        self._root = runs_root

    def build(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        top = QHBoxLayout()
        title = QLabel("运行列表")
        title.setStyleSheet("font-size: 18px; font-weight: 600;")
        self._refresh = QPushButton("刷新")
        self._refresh.clicked.connect(self.reload)
        self._delete = QPushButton("删除选中")
        self._delete.setProperty("flat", True)
        self._delete.clicked.connect(self._delete_selected)
        top.addWidget(title)
        top.addStretch(1)
        top.addWidget(self._refresh)
        top.addWidget(self._delete)

        self._table = QTableWidget(0, len(_COLUMNS))
        self._table.setHorizontalHeaderLabels(_COLUMNS)
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._table.customContextMenuRequested.connect(self._context_menu)
        self._table.cellDoubleClicked.connect(self._open_row)

        layout.addLayout(top)
        layout.addWidget(self._table)
        self.reload()
        return widget

    def reload(self) -> None:
        """重新加载列表。"""
        rows = load_runs(self._root)
        self._table.setRowCount(len(rows))
        for row, summary in enumerate(rows):
            self._set_row(row, summary)

    def _set_row(self, row: int, summary: RunSummary) -> None:
        if summary.problem:
            values = [summary.run_id, "", "", "", "", "", "", "", "版本不符/损坏"]
        else:
            values = [
                summary.run_id,
                summary.created_at,
                summary.model,
                summary.guardrail_name,
                summary.dataset,
                _fmt_rate(summary.asr),
                _fmt_rate(summary.false_positive_rate),
                _fmt_rate(summary.f1),
                "正常",
            ]
        for column, value in enumerate(values):
            item = QTableWidgetItem(value)
            if column == 0:
                item.setData(Qt.ItemDataRole.UserRole, summary.run_id)
            self._table.setItem(row, column, item)

    def _selected_run_id(self) -> str | None:
        row = self._table.currentRow()
        if row < 0:
            return None
        item = self._table.item(row, 0)
        return None if item is None else item.data(Qt.ItemDataRole.UserRole)

    def _open_row(self, row: int, _column: int) -> None:
        item = self._table.item(row, 0)
        if item is None:
            return
        run_id = item.data(Qt.ItemDataRole.UserRole)
        self._on_open(run_id)

    def _delete_selected(self) -> None:
        run_id = self._selected_run_id()
        if run_id is None:
            return
        self._confirm_delete(run_id)

    def _context_menu(self, position) -> None:  # type: ignore[no-untyped-def]
        run_id = self._selected_run_id()
        if run_id is None:
            return
        menu = QMenu(self._table)
        delete_action = QAction("删除运行产物", menu)
        delete_action.triggered.connect(lambda: self._confirm_delete(run_id))
        menu.addAction(delete_action)
        menu.exec(self._table.viewport().mapToGlobal(position))

    def _confirm_delete(self, run_id: str) -> None:
        answer = QMessageBox.question(
            self._table,
            "删除运行产物",
            f"确定删除运行 {run_id} 的全部产物吗？此操作不可撤销。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            delete_run(self._root, run_id)
        except Exception as exc:
            QMessageBox.critical(self._table, "删除失败", str(exc))
            return
        self.reload()
