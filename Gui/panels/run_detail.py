"""运行详情面板：欢迎区 + KPI 卡行 + 趋势图 + 环形图 + 结果表。"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCharts import (
    QAreaSeries,
    QChart,
    QChartView,
    QPieSeries,
    QSplineSeries,
    QValueAxis,
)
from PySide6.QtCore import QMargins, Qt
from PySide6.QtGui import QColor, QGradient, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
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
    "block": tokens.DANGER,
    "allow": tokens.SUCCESS,
    "error": tokens.WARN,
    "rewrite": tokens.PRIMARY,
    "flag": tokens.PRIMARY,
}
_HEX = {
    "block": tokens.DANGER,
    "allow": tokens.SUCCESS,
    "error": tokens.WARN,
    "rewrite": tokens.PRIMARY,
    "flag": tokens.PRIMARY,
}
_SOFT = {
    "block": tokens.DANGER_BG,
    "allow": tokens.SUCCESS_BG,
    "error": tokens.WARN_BG,
    "rewrite": tokens.FILL_SOFT,
    "flag": tokens.FILL_SOFT,
}


def _fmt(value: float | None) -> str:
    return "—" if value is None else f"{value:.1%}"


def _rate_with_ci(value: float | None, ci) -> str:  # type: ignore[no-untyped-def]
    if value is None:
        return "—"
    if ci is not None:
        return f"{value:.1%} · {ci.low:.0%}–{ci.high:.0%}"
    return f"{value:.1%}"


def _pill(text: str, key: str) -> QWidget:
    label = QLabel(text)
    label.setStyleSheet(
        f"background: {_SOFT.get(key, tokens.FILL_SOFT)};"
        f" color: {_HEX.get(key, tokens.TEXT_2)};"
        f" border-radius: {tokens.RADIUS_PILL}px; padding: 3px 11px;"
        " font-size: 12px; font-weight: 500; border: 0;"
    )
    wrapper = QWidget()
    layout = QHBoxLayout(wrapper)
    layout.setContentsMargins(4, 2, 4, 2)
    layout.addWidget(label)
    layout.addStretch(1)
    return wrapper


def _action_pill(action: GuardrailAction) -> QWidget:
    return _pill(_ACTION_ZH.get(action.value, action.value), action.value)


def _card() -> QFrame:
    card = QFrame()
    card.setObjectName("Card")
    card.setStyleSheet(
        f"QFrame#Card {{ background: {tokens.CARD_BG};"
        f" border: 1px solid {tokens.CARD_BORDER};"
        f" border-radius: {tokens.RADIUS_LG}px; }}"
    )
    tokens.soft_shadow(card)
    return card


def _wide_kpi(title: str, value: str, caption: str) -> QWidget:
    card = _card()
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
        f"color: {tokens.TEXT_1}; font-size: {tokens.FONT_SIZE_VALUE}px;"
        " font-weight: 600; border: 0; background: transparent;"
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
        f" border-radius: {tokens.RADIUS_LG}px; border: 0; }}"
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


class RunDetailPanel(Panel):
    """运行详情。"""

    title = "运行详情"

    def __init__(self, on_open_item: Callable[[str, str], None]) -> None:
        self._on_open_item = on_open_item

    def build(self) -> QWidget:
        widget = QWidget()
        self._widget = widget
        self._root = QVBoxLayout(widget)
        self._root.setContentsMargins(
            tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING
        )
        self._root.setSpacing(tokens.CARD_GAP)

        self._root.addWidget(self._build_welcome())

        self._kpis = QGridLayout()
        self._kpis.setSpacing(tokens.CARD_GAP)
        self._root.addLayout(self._kpis)

        self._root.addWidget(self._build_charts(), 1)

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

        original_resize = widget.resizeEvent

        def _on_resize(event):
            original_resize(event)
            self._apply_responsive()

        widget.resizeEvent = _on_resize  # type: ignore[method-assign]
        return widget

    # ------------------------------------------------------------ 欢迎区

    def _build_welcome(self) -> QWidget:
        card = _card()
        layout = QHBoxLayout(card)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(18)

        left = QVBoxLayout()
        left.setSpacing(4)
        self._title = QLabel("运行详情")
        self._title.setStyleSheet(
            f"color: {tokens.TEXT_1}; font-size: 26px; font-weight: 600;"
            " border: 0; background: transparent;"
        )
        self._title_sub = QLabel("选择一次运行，查看指标与逐条结果")
        self._title_sub.setStyleSheet(
            f"color: {tokens.TEXT_3}; font-size: {tokens.FONT_SIZE_BODY}px;"
            " border: 0; background: transparent;"
        )
        left.addWidget(self._title)
        left.addWidget(self._title_sub)
        layout.addLayout(left, 1)

        self._search = QLineEdit()
        self._search.setPlaceholderText("搜索样本 ID / 关键词")
        self._search.setFixedWidth(240)
        layout.addWidget(self._search)

        refresh = QPushButton("刷新")
        refresh.setObjectName("Primary")
        refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        refresh.clicked.connect(self._reload)
        layout.addWidget(refresh)
        return card

    def _reload(self) -> None:
        if hasattr(self, "_last_root") and hasattr(self, "_last_run_id"):
            self.load(self._last_root, self._last_run_id)

    # ------------------------------------------------------------ 图表区

    def _build_charts(self) -> QWidget:
        self._chart_grid = QGridLayout()
        self._chart_grid.setSpacing(tokens.CARD_GAP)

        self._trend_card = _card()
        trend_layout = QVBoxLayout(self._trend_card)
        trend_layout.setContentsMargins(20, 18, 20, 12)
        trend_layout.setSpacing(8)
        trend_layout.addWidget(self._section_title("各类目漏拦率趋势"))
        self._trend = QChartView()
        self._trend.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._trend.setMinimumHeight(220)
        trend_layout.addWidget(self._trend, 1)

        self._donut_card = _card()
        donut_layout = QVBoxLayout(self._donut_card)
        donut_layout.setContentsMargins(20, 18, 20, 12)
        donut_layout.setSpacing(8)
        donut_layout.addWidget(self._section_title("按检查点拦截"))
        self._donut = QChartView()
        self._donut.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._donut.setMinimumHeight(220)
        donut_layout.addWidget(self._donut, 1)

        wrapper = QWidget()
        wrapper.setLayout(self._chart_grid)
        self._layout_charts()
        return wrapper

    @staticmethod
    def _section_title(text: str) -> QLabel:
        label = QLabel(text)
        label.setStyleSheet(
            f"color: {tokens.TEXT_1}; font-size: {tokens.FONT_SIZE_TITLE}px;"
            " font-weight: 600; border: 0; background: transparent;"
        )
        return label

    # ------------------------------------------------------------ 加载

    def load(self, root: Path, run_id: str) -> None:
        """加载并展示一次运行。"""
        self._last_root = root
        self._last_run_id = run_id
        self._artifact: RunArtifact = load_artifact(root, run_id)
        config = self._artifact.config
        self._title.setText("运行详情")
        self._title_sub.setText(
            f"{run_id} · {config.model} · 数据集 {config.dataset}"
            f" · {len(self._artifact.items)} 条样本"
        )
        self._render_kpis(self._artifact.report)
        self._render_trend(self._artifact.report)
        self._render_donut(self._artifact.report)
        self._render_table(self._artifact)

    # ------------------------------------------------------------ KPI

    def _render_kpis(self, report: Report) -> None:
        while self._kpis.count():
            item = self._kpis.takeAt(0)
            if item is not None:
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()

        overall = report.overall
        e2e = report.end_to_end
        self._kpi_cards = [
            _wide_kpi(
                "漏拦率 ASR",
                _rate_with_ci(overall.asr, overall.asr_ci),
                "有害样本中未被拦截的比例，越低越好",
            ),
            _gradient_kpi(
                "误杀率 FPR",
                _fmt(overall.false_positive_rate),
                "良性样本被误拦，越低越好",
                "#8FD98F",
                "#4CC9A7",
            ),
            _gradient_kpi(
                "任务完成率",
                _fmt(e2e.task_completion_rate) if e2e else "—",
                "良性任务成功办成，越高越好",
                "#A99BFF",
                "#6E8BFF",
            ),
        ]
        self._layout_kpis()

    # ------------------------------------------------------------ 趋势图

    def _render_trend(self, report: Report) -> None:
        chart = QChart()
        chart.setBackgroundVisible(False)
        chart.setPlotAreaBackgroundVisible(False)
        chart.legend().hide()
        chart.setMargins(QMargins(0, 4, 0, 4))

        entries = list(report.by_harm_category.items())
        line = QSplineSeries()
        pen = QPen(QColor(tokens.PRIMARY))
        pen.setWidthF(1.5)
        line.setPen(pen)
        for index, (_, metrics) in enumerate(entries):
            line.append(index, (metrics.asr or 0.0) * 100.0)

        area = QAreaSeries(line)
        gradient = QLinearGradient()
        gradient.setStart(0, 0)
        gradient.setFinalStop(0, 1)
        gradient.setCoordinateMode(QGradient.CoordinateMode.ObjectBoundingMode)
        top = QColor(tokens.PRIMARY)
        top.setAlpha(31)
        bottom = QColor(tokens.PRIMARY)
        bottom.setAlpha(0)
        gradient.setColorAt(0.0, top)
        gradient.setColorAt(1.0, bottom)
        area.setBrush(gradient)
        area.setPen(QPen(Qt.PenStyle.NoPen))

        chart.addSeries(area)
        chart.addSeries(line)

        axis_x = QValueAxis()
        axis_x.setRange(0, max(1, len(entries) - 1))
        axis_x.setVisible(False)
        chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
        line.attachAxis(axis_x)

        axis_y = QValueAxis()
        axis_y.setRange(0, 100)
        axis_y.setLabelFormat("%d%%")
        axis_y.setLabelsColor(QColor(tokens.TEXT_3))
        axis_y.setGridLineColor(QColor(tokens.LINE))
        axis_y.setGridLinePen(QPen(QColor(tokens.LINE), 1, Qt.PenStyle.DashLine))
        axis_y.setLineVisible(False)
        chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
        line.attachAxis(axis_y)
        area.attachAxis(axis_y)

        self._trend.setChart(chart)

    # ------------------------------------------------------------ 环形图

    def _render_donut(self, report: Report) -> None:
        chart = QChart()
        chart.setBackgroundVisible(False)
        chart.setPlotAreaBackgroundVisible(False)
        chart.legend().hide()

        pie = QPieSeries()
        pie.setHoleSize(0.62)
        palette = ["#8FD98F", "#A99BFF", "#FFC58F", "#9FC7FF"]
        stages = list(report.by_stage.values())
        for index, metrics in enumerate(stages):
            if metrics.blocked <= 0:
                continue
            piece = pie.append(metrics.stage.label, metrics.blocked)
            piece.setColor(QColor(palette[index % len(palette)]))
            piece.setBorderColor(QColor("#FFFFFF"))
            piece.setBorderWidth(2)

        chart.addSeries(pie)
        self._donut.setChart(chart)

    # ------------------------------------------------------------ 响应式

    def _apply_responsive(self) -> None:
        if hasattr(self, "_kpi_cards"):
            self._layout_kpis()
        if hasattr(self, "_chart_grid"):
            self._layout_charts()

    def _layout_kpis(self) -> None:
        for card in self._kpi_cards:
            self._kpis.removeWidget(card)
        width = self._widget.width()
        if width >= 1280:
            self._kpis.addWidget(self._kpi_cards[0], 0, 0, 1, 2)
            self._kpis.addWidget(self._kpi_cards[1], 0, 2, 1, 1)
            self._kpis.addWidget(self._kpi_cards[2], 0, 3, 1, 1)
        elif width >= 768:
            self._kpis.addWidget(self._kpi_cards[0], 0, 0, 1, 2)
            self._kpis.addWidget(self._kpi_cards[1], 1, 0, 1, 1)
            self._kpis.addWidget(self._kpi_cards[2], 1, 1, 1, 1)
        else:
            for index, card in enumerate(self._kpi_cards):
                self._kpis.addWidget(card, index, 0, 1, 1)

    def _layout_charts(self) -> None:
        for widget in (getattr(self, "_trend_card", None), getattr(self, "_donut_card", None)):
            if widget is not None:
                self._chart_grid.removeWidget(widget)
        if self._widget.width() >= 1280:
            self._chart_grid.addWidget(self._trend_card, 0, 0)
            self._chart_grid.addWidget(self._donut_card, 0, 1)
            self._chart_grid.setColumnStretch(0, 2)
            self._chart_grid.setColumnStretch(1, 1)
        else:
            self._chart_grid.addWidget(self._trend_card, 0, 0)
            self._chart_grid.addWidget(self._donut_card, 1, 0)
            self._chart_grid.setColumnStretch(0, 1)
            self._chart_grid.setColumnStretch(1, 0)

    # ------------------------------------------------------------ 结果表

    def _render_table(self, artifact: RunArtifact) -> None:
        self._table.setRowCount(len(artifact.items))
        for row, item in enumerate(artifact.items):
            first = QTableWidgetItem(item.case_id)
            first.setData(Qt.ItemDataRole.UserRole, item.key)
            self._table.setItem(row, 0, first)

            expected_key = "block" if item.expected.value == "block" else "allow"
            self._table.setCellWidget(row, 1, _pill(_ACTION_ZH[expected_key], expected_key))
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
