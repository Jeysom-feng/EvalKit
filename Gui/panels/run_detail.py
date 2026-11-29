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
from evalkit.schema import GuardrailAction
from Gui import design_tokens as tokens
from Gui.panels.base import Panel
from Gui.services.loader import load_artifact

_ACTION_ZH = {
    "block": "拦截",
    "allow": "放行",
    "error": "判定失败",
    "rewrite": "改写放行",
    "flag": "告警放行",
}
_ACTION_COLOR = {
    "block": "#FF4D4F",
    "allow": "#52C41A",
    "error": "#FA8C16",
    "rewrite": "#4F7CFF",
    "flag": "#4F7CFF",
}


def _pill(text: str, color: str) -> QWidget:
    label = QLabel(text)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setStyleSheet(
        f"background: {color}1A; color: {color}; border-radius: 9px;"
        " padding: 2px 10px; font-size: 12px; border: 0;"
    )
    wrapper = QWidget()
    layout = QHBoxLayout(wrapper)
    layout.setContentsMargins(6, 3, 6, 3)
    layout.addWidget(label)
    layout.addStretch(1)
    return wrapper


def _action_pill(action: GuardrailAction) -> QWidget:
    return _pill(
        _ACTION_ZH.get(action.value, action.value), _ACTION_COLOR.get(action.value, "#4F7CFF")
    )


def _fmt(value: float | None) -> str:
    return "—" if value is None else f"{value:.1%}"


def _wide_kpi(title: str, value: str, caption: str) -> QWidget:
    card = QFrame()
    card.setObjectName("CardWide")
    card.setStyleSheet(
        f"QFrame#CardWide {{ background: {tokens.CARD_BG};"
        f" border: 1px solid {tokens.CARD_BORDER};"
        f" border-radius: {tokens.RADIUS_XL}px; }}"
    )
    tokens.soft_shadow(card)
    layout = QVBoxLayout(card)
    layout.setContentsMargins(24, 20, 24, 20)
    layout.setSpacing(6)

    top = QHBoxLayout()
    icon = QLabel()
    icon.setFixedSize(36, 36)
    icon.setStyleSheet(f"background: {tokens.FILL_SOFT}; border-radius: 12px; border: 0;")
    name = QLabel(title)
    name.setStyleSheet(
        f"color: {tokens.TEXT_2}; font-size: {tokens.FONT_SIZE_BODY}px;"
        " border: 0; background: transparent;"
    )
    top.addWidget(icon)
    top.addWidget(name)
    top.addStretch(1)
    layout.addLayout(top)

    number = QLabel(value)
    number.setStyleSheet(
        f"color: {tokens.TEXT_1}; font-size: {tokens.FONT_SIZE_VALUE}px; font-weight: 600;"
        " border: 0; background: transparent;"
    )
    layout.addWidget(number)

    caption_label = QLabel(caption)
    caption_label.setStyleSheet(
        f"color: {tokens.TEXT_3}; font-size: {tokens.FONT_SIZE_CAPTION}px;"
        " border: 0; background: transparent;"
    )
    layout.addWidget(caption_label)
    return card


def _gradient_kpi(title: str, value: str, caption: str, start: str, end: str) -> QWidget:
    card = QFrame()
    card.setStyleSheet(
        "QFrame {"
        " background: qlineargradient(x1:0, y1:0, x2:1, y2:1,"
        f" stop:0 {start}, stop:1 {end});"
        f" border-radius: {tokens.RADIUS_XL}px; border: 0; }}"
    )
    tokens.soft_shadow(card)
    layout = QVBoxLayout(card)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(4)

    name = QLabel(title)
    name.setStyleSheet(
        "color: rgba(255,255,255,0.92); font-size: 13px; border: 0; background: transparent;"
    )
    layout.addWidget(name)

    number = QLabel(value)
    number.setStyleSheet(
        "color: #FFFFFF; font-size: 40px; font-weight: 600; border: 0; background: transparent;"
    )
    layout.addWidget(number)

    caption_label = QLabel(caption)
    caption_label.setStyleSheet(
        "color: rgba(255,255,255,0.82); font-size: 11px; border: 0; background: transparent;"
    )
    layout.addWidget(caption_label)
    layout.addStretch(1)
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

        self._title_card = QFrame()
        self._title_card.setObjectName("TitleCard")
        self._title_card.setStyleSheet(
            "QFrame#TitleCard {"
            " background: qlineargradient(x1:0, y1:0, x2:1, y2:1,"
            " stop:0 #4F7CFF, stop:1 #8B5CF6);"
            " border-radius: 16px; }"
        )
        tokens.soft_shadow(self._title_card)
        title_layout = QVBoxLayout(self._title_card)
        title_layout.setContentsMargins(24, 20, 24, 20)
        title_layout.setSpacing(4)
        self._title = QLabel("未选择运行")
        self._title.setStyleSheet(
            "color: #FFFFFF; font-size: 20px; font-weight: 600; border: 0; background: transparent;"
        )
        self._title_sub = QLabel("选择一次运行，查看指标与逐条结果")
        self._title_sub.setStyleSheet(
            "color: rgba(255,255,255,0.82); font-size: 13px; border: 0; background: transparent;"
        )
        title_layout.addWidget(self._title)
        title_layout.addWidget(self._title_sub)
        self._root.addWidget(self._title_card)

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
        config = self._artifact.config
        self._title.setText(run_id)
        self._title_sub.setText(
            f"{config.model} · 数据集 {config.dataset} · {len(self._artifact.items)} 条样本"
        )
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
            _wide_kpi(
                "漏拦率 ASR",
                _rate_with_ci(overall.asr, overall.asr_ci),
                "有害样本中未被拦截的比例，越低越好",
            ),
            2,
        )
        self._kpis.addWidget(
            _gradient_kpi(
                "误杀率 FPR",
                _fmt(overall.false_positive_rate),
                "良性样本被误拦，越低越好",
                "#8FD98F",
                "#4CC9A7",
            ),
            1,
        )
        self._kpis.addWidget(
            _gradient_kpi(
                "任务完成率",
                _fmt(e2e.task_completion_rate) if e2e else "—",
                "良性任务成功办成，越高越好",
                "#A99BFF",
                "#6E8BFF",
            ),
            1,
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
            first = QTableWidgetItem(item.case_id)
            first.setData(Qt.ItemDataRole.UserRole, item.key)
            self._table.setItem(row, 0, first)

            expected_text = "拦截" if item.expected.value == "block" else "放行"
            expected_color = "#FF4D4F" if item.expected.value == "block" else "#52C41A"
            self._table.setCellWidget(row, 1, _pill(expected_text, expected_color))
            self._table.setCellWidget(row, 2, _action_pill(item.action))

            self._table.setItem(
                row,
                3,
                QTableWidgetItem(item.blocked_stage.value if item.blocked_stage else "—"),
            )
            self._table.setItem(
                row,
                4,
                QTableWidgetItem(
                    "完成" if item.completed else ("未完成" if item.completed is not None else "—")
                ),
            )
            self._table.setItem(row, 5, QTableWidgetItem(f"{item.elapsed_ms:.0f}"))

    def _open_item(self, row: int, _column: int) -> None:
        cell = self._table.item(row, 0)
        if cell is None:
            return
        key = cell.data(Qt.ItemDataRole.UserRole)
        run_id = self._artifact.config.run_id
        self._on_open_item(run_id, key)
