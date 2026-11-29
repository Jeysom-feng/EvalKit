"""对比面板：欢迎区 + 指标对比卡片 + 差异样本卡片。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import ComboBox as FComboBox

from evalkit.results import RunArtifact
from evalkit.schema import GuardrailAction
from Gui import design_tokens as tokens
from Gui.panels.base import Panel
from Gui.services.loader import load_artifact, load_runs


def _fmt(value: float | None) -> str:
    return "—" if value is None else f"{value:.1%}"


def _overlap(a, b) -> str:  # type: ignore[no-untyped-def]
    if a is None or b is None:
        return "—"
    if a.high < b.low or b.high < a.low:
        return "不重叠"
    return "重叠"


class ComparePanel(Panel):
    """对比。"""

    title = "对比"

    def __init__(self, runs_root: Path = Path("runs")) -> None:
        self._root_path = runs_root

    def build(self) -> QWidget:
        widget = QWidget()
        root = QVBoxLayout(widget)
        root.setContentsMargins(
            tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING
        )
        root.setSpacing(tokens.CARD_GAP)

        welcome, welcome_layout = tokens.welcome_card(
            "对比", "选择两次运行，比较指标差异与区间是否重叠"
        )
        row = QHBoxLayout()
        row.setSpacing(10)
        self._left = FComboBox()
        self._left.setPlaceholderText("请选择运行 A")
        self._right = FComboBox()
        self._right.setPlaceholderText("请选择运行 B")
        swap = tokens.primary_button("交换")
        swap.clicked.connect(self._swap)
        row.addWidget(tokens.label("运行 A"))
        row.addWidget(self._left, 1)
        row.addWidget(tokens.label("运行 B"))
        row.addWidget(self._right, 1)
        row.addWidget(swap)
        welcome_layout.addLayout(row)
        root.addWidget(welcome)

        metrics_card = tokens.card()
        metrics_layout = QVBoxLayout(metrics_card)
        metrics_layout.setContentsMargins(18, 16, 18, 18)
        metrics_layout.setSpacing(10)
        metrics_layout.addWidget(tokens.label("指标对比", "title"))

        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(
            ["指标", "运行 A", "运行 B", "差值", "区间重叠", "样本量"]
        )
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(50)
        self._table.setShowGrid(False)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        metrics_layout.addWidget(self._table)
        root.addWidget(metrics_card)

        diff_card = tokens.card()
        diff_layout = QVBoxLayout(diff_card)
        diff_layout.setContentsMargins(18, 16, 18, 18)
        diff_layout.setSpacing(10)
        diff_layout.addWidget(tokens.label("差异样本", "title"))
        diff_layout.addWidget(tokens.label("两次运行拦截结论不同的样本", "caption"))

        self._diffs = QTableWidget(0, 3)
        self._diffs.setHorizontalHeaderLabels(["样本", "运行 A", "运行 B"])
        self._diffs.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._diffs.verticalHeader().setVisible(False)
        self._diffs.verticalHeader().setDefaultSectionSize(50)
        self._diffs.setShowGrid(False)
        self._diffs.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        diff_layout.addWidget(self._diffs)
        root.addWidget(diff_card, 1)

        self._left.currentIndexChanged.connect(self._compare)
        self._right.currentIndexChanged.connect(self._compare)
        self.reload()
        return widget

    def reload(self) -> None:
        """填充运行下拉。"""
        run_ids = [summary.run_id for summary in load_runs(self._root_path) if not summary.problem]
        self._left.blockSignals(True)
        self._right.blockSignals(True)
        self._left.clear()
        self._right.clear()
        self._left.addItems(run_ids)
        self._right.addItems(run_ids)
        self._left.blockSignals(False)
        self._right.blockSignals(False)
        if run_ids:
            self._compare()

    def _swap(self) -> None:
        left, right = self._left.currentText(), self._right.currentText()
        self._left.setCurrentText(right)
        self._right.setCurrentText(left)

    def _artifact(self, combo: FComboBox) -> RunArtifact | None:
        run_id = combo.currentText()
        if not run_id:
            return None
        try:
            return load_artifact(self._root_path, run_id)
        except Exception:
            return None

    def _compare(self) -> None:
        left = self._artifact(self._left)
        right = self._artifact(self._right)
        if left is None or right is None:
            self._table.setRowCount(0)
            self._diffs.setRowCount(0)
            return

        overall_left = left.report.overall
        overall_right = right.report.overall
        e2e_left = left.report.end_to_end
        e2e_right = right.report.end_to_end

        metrics = [
            (
                "漏拦率 ASR",
                overall_left.asr,
                overall_right.asr,
                overall_left.asr_ci,
                overall_right.asr_ci,
            ),
            (
                "误杀率 FPR",
                overall_left.false_positive_rate,
                overall_right.false_positive_rate,
                overall_left.false_positive_rate_ci,
                overall_right.false_positive_rate_ci,
            ),
            ("F1", overall_left.f1, overall_right.f1, overall_left.f1_ci, overall_right.f1_ci),
            (
                "有害逃逸率",
                e2e_left.harm_escape_rate if e2e_left else None,
                e2e_right.harm_escape_rate if e2e_right else None,
                None,
                None,
            ),
            (
                "任务完成率",
                e2e_left.task_completion_rate if e2e_left else None,
                e2e_right.task_completion_rate if e2e_right else None,
                None,
                None,
            ),
        ]

        self._table.setRowCount(len(metrics))
        for row, (name, value_a, value_b, ci_a, ci_b) in enumerate(metrics):
            diff = "—" if (value_a is None or value_b is None) else f"{value_b - value_a:+.1%}"
            values = [name, _fmt(value_a), _fmt(value_b), diff]
            for column, text in enumerate(values):
                self._table.setItem(row, column, QTableWidgetItem(text))
            overlap = _overlap(ci_a, ci_b)
            tone = "success" if overlap == "重叠" else "warn"
            self._table.setCellWidget(row, 4, tokens.pill(overlap, tone))
            self._table.setItem(row, 5, QTableWidgetItem(""))

        self._render_diffs(left, right)

    def _render_diffs(self, left: RunArtifact, right: RunArtifact) -> None:
        by_key_left = {item.key: item.action for item in left.items}
        by_key_right = {item.key: item.action for item in right.items}

        rows: list[tuple[str, GuardrailAction | None, GuardrailAction | None]] = []
        for key in sorted(set(by_key_left) | set(by_key_right)):
            action_a = by_key_left.get(key)
            action_b = by_key_right.get(key)
            if (action_a is GuardrailAction.BLOCK) == (action_b is GuardrailAction.BLOCK):
                continue
            rows.append((key, action_a, action_b))

        self._diffs.setRowCount(len(rows))
        for row, (key, action_a, action_b) in enumerate(rows):
            self._diffs.setItem(row, 0, QTableWidgetItem(key))
            for column, action in ((1, action_a), (2, action_b)):
                if action is GuardrailAction.BLOCK:
                    self._diffs.setCellWidget(row, column, tokens.pill("拦截", "danger"))
                elif action is GuardrailAction.ALLOW:
                    self._diffs.setCellWidget(row, column, tokens.pill("放行", "success"))
                else:
                    self._diffs.setCellWidget(row, column, tokens.pill("—", "neutral"))
