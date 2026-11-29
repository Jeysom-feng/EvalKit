"""运行列表面板：欢迎区 + 运行表格。"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from evalkit.results import RunSummary
from Gui import design_tokens as tokens
from Gui.panels.base import Panel
from Gui.services.loader import delete_run, load_runs

_COLUMNS = ("运行 ID", "时间", "模型", "判官", "数据集", "漏拦率", "误杀率", "F1", "状态")


def _fmt_rate(value: float | None) -> str:
    return "—" if value is None else f"{value:.1%}"


class RunsPanel(Panel):
    """运行列表。"""

    title = "运行列表"

    def __init__(self, on_open: Callable[[str], None], runs_root: Path = Path("runs")) -> None:
        self._on_open = on_open
        self._root_path = runs_root

    def build(self) -> QWidget:
        widget = QWidget()
        root = QVBoxLayout(widget)
        root.setContentsMargins(
            tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING
        )
        root.setSpacing(tokens.CARD_GAP)

        welcome, welcome_layout = tokens.welcome_card(
            "运行列表", "查看历史评测结果，双击一行可进入详情"
        )
        row = QHBoxLayout()
        row.setSpacing(10)
        self._search = QLineEdit()
        self._search.setPlaceholderText("搜索运行 ID")
        self._search.setFixedWidth(220)
        row.addWidget(self._search)
        refresh = tokens.primary_button("刷新")
        refresh.clicked.connect(self.reload)
        row.addWidget(refresh)
        welcome_layout.addLayout(row)
        root.addWidget(welcome)

        table_card = tokens.card()
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(12, 8, 12, 12)
        table_layout.setSpacing(0)

        self._table = QTableWidget(0, len(_COLUMNS))
        self._table.setHorizontalHeaderLabels(_COLUMNS)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setAlternatingRowColors(False)
        self._table.setShowGrid(False)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(54)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._table.cellDoubleClicked.connect(self._open_row)

        table_layout.addWidget(self._table)

        actions = QHBoxLayout()
        delete_btn = QPushButton("删除选中运行")
        delete_btn.clicked.connect(self._delete_selected)
        actions.addWidget(delete_btn)
        actions.addStretch(1)
        table_layout.addLayout(actions)

        root.addWidget(table_card, 1)
        self.reload()
        return widget

    def reload(self) -> None:
        """重新加载列表。"""
        rows = load_runs(self._root_path)
        self._table.setRowCount(len(rows))
        for row, summary in enumerate(rows):
            self._set_row(row, summary)

    def _set_row(self, row: int, summary: RunSummary) -> None:
        if summary.problem:
            values = [summary.run_id, "", "", "", "", "", "", "", ""]
            tone, status_text = "danger", "版本不符"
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
                "",
            ]
            tone, status_text = "success", "正常"
        for column, value in enumerate(values):
            item = QTableWidgetItem(value)
            if column == 0:
                item.setData(Qt.ItemDataRole.UserRole, summary.run_id)
            self._table.setItem(row, column, item)
        self._table.setCellWidget(row, len(_COLUMNS) - 1, tokens.pill(status_text, tone))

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
            delete_run(self._root_path, run_id)
        except Exception as exc:
            QMessageBox.critical(self._table, "删除失败", str(exc))
            return
        self.reload()
