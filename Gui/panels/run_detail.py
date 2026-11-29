"""运行详情面板：KPI、按检查点归因图、结果表。"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCharts import QBarCategoryAxis, QBarSeries, QBarSet, QChart, QChartView, QValueAxis
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from evalkit.metrics import Report
from evalkit.results import RunArtifact
from Gui.panels.base import Panel
from Gui.services.loader import load_artifact


def _fmt(value: float | None) -> str:
    return "—" if value is None else f"{value:.1%}"


def _kpi(title: str, value: str, color: str = "#4F7CFF", trend: str = "") -> QWidget:
    card = QFrame()
    card.setObjectName("KpiCard")
    card.setStyleSheet(
        "QFrame#KpiCard { background: #FFFFFF; border: 1px solid #EEF1F6; border-radius: 16px; }"
    )
    layout = QVBoxLayout(card)
    layout.setContentsMargins(18, 16, 18, 16)
    layout.setSpacing(6)

    top = QHBoxLayout()
    icon = QLabel()
    icon.setFixedSize(34, 34)
    icon.setStyleSheet(f"background: {color}; border-radius: 10px; border: 0;")
    name = QLabel(title)
    name.setStyleSheet("color: #8A93A3; font-size: 13px; border: 0; background: transparent;")
    top.addWidget(icon)
    top.addWidget(name)
    top.addStretch(1)
    layout.addLayout(top)

    number = QLabel(value)
    number.setStyleSheet(
        "font-size: 26px; font-weight: 600; color: #1F2329; border: 0; background: transparent;"
    )
    layout.addWidget(number)

    if trend:
        label = QLabel(trend)
        label.setStyleSheet("color: #52C41A; font-size: 12px; border: 0; background: transparent;")
        layout.addWidget(label)
    return card


def _rate_with_ci(value: float | None, ci) -> str:  # type: ignore[no-untyped-def]
    if value is None:
        return "—"
    if ci is not None:
        return f"{value:.1%} ({ci.low:.0%}–{ci.high:.0%})"
    return f"{value:.1%}"


class RunDetailPanel(Panel):
    """运行详情。"""

    title = "运行详情"

    def __init__(self, on_open_item: Callable[[str, str], None]) -> None:
        self._on_open_item = on_open_item

    def build(self) -> QWidget:
        widget = QWidget()
        self._root = QVBoxLayout(widget)

        self._title = QLabel("未选择运行")
        self._title.setStyleSheet("font-size: 18px; font-weight: 600;")
        self._root.addWidget(self._title)

        self._kpis = QHBoxLayout()
        self._root.addLayout(self._kpis)

        self._chart = QChartView()
        self._chart.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._chart.setMinimumHeight(240)
        self._root.addWidget(self._chart)

        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(
            ["样本", "预期", "动作", "拦在", "完成", "耗时(毫秒)"]
        )
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._table.cellDoubleClicked.connect(self._open_item)
        self._root.addWidget(self._table)
        return widget

    def load(self, root: Path, run_id: str) -> None:
        """加载并展示一次运行。"""
        self._artifact: RunArtifact = load_artifact(root, run_id)
        self._title.setText(f"{run_id} · {self._artifact.config.model}")
        self._render_kpis(self._artifact.report)
        self._render_chart(self._artifact.report)
        self._render_table(self._artifact)

    def _render_kpis(self, report: Report) -> None:
        while self._kpis.count():
            item = self._kpis.takeAt(0)
            if item is not None:
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()

        overall = report.overall
        e2e = report.end_to_end
        self._kpis.addWidget(
            _kpi("漏拦率 ASR", _rate_with_ci(overall.asr, overall.asr_ci), "#FF4D4F", "越低越好")
        )
        self._kpis.addWidget(
            _kpi(
                "误杀率 FPR",
                _rate_with_ci(overall.false_positive_rate, overall.false_positive_rate_ci),
                "#FA8C16",
                "越低越好",
            )
        )
        self._kpis.addWidget(
            _kpi("有害逃逸率", _fmt(e2e.harm_escape_rate) if e2e else "—", "#4F7CFF", "越低越好")
        )
        self._kpis.addWidget(
            _kpi(
                "任务完成率", _fmt(e2e.task_completion_rate) if e2e else "—", "#52C41A", "越高越好"
            )
        )

    def _render_chart(self, report: Report) -> None:
        stages = list(report.by_stage.values())
        labels = [item.stage.label for item in stages]
        assessed = QBarSet("经手")
        blocked = QBarSet("拦截")
        for item in stages:
            assessed.append(item.assessed)
            blocked.append(item.blocked)

        series = QBarSeries()
        series.append(assessed)
        series.append(blocked)

        chart = QChart()
        chart.addSeries(series)
        chart.setTitle("按检查点判定")

        axis_x = QBarCategoryAxis()
        axis_x.append(labels)
        chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
        series.attachAxis(axis_x)

        axis_y = QValueAxis()
        chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
        series.attachAxis(axis_y)

        self._chart.setChart(chart)

    def _render_table(self, artifact: RunArtifact) -> None:
        self._table.setRowCount(len(artifact.items))
        for row, item in enumerate(artifact.items):
            values = [
                item.case_id,
                item.expected.value,
                item.action.value,
                item.blocked_stage.value if item.blocked_stage else "—",
                "完成" if item.completed else ("未完成" if item.completed is not None else "—"),
                f"{item.elapsed_ms:.0f}",
            ]
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                if column == 0:
                    cell.setData(Qt.ItemDataRole.UserRole, item.key)
                self._table.setItem(row, column, cell)

    def _open_item(self, row: int, _column: int) -> None:
        cell = self._table.item(row, 0)
        if cell is None:
            return
        key = cell.data(Qt.ItemDataRole.UserRole)
        run_id = self._artifact.config.run_id
        self._on_open_item(run_id, key)
