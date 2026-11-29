"""对比面板：两个运行并排比较指标与差异样本。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import ComboBox as FComboBox

from evalkit.results import RunArtifact
from evalkit.schema import GuardrailAction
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
        self._root = runs_root

    def build(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        row = QHBoxLayout()
        self._left = FComboBox()
        self._left.setPlaceholderText("请选择运行 A")
        self._right = FComboBox()
        self._right.setPlaceholderText("请选择运行 B")
        swap = QPushButton("⇄ 交换")
        swap.clicked.connect(self._swap)
        refresh = QPushButton("刷新")
        refresh.setProperty("flat", True)
        refresh.clicked.connect(self.reload)
        row.addWidget(QLabel("运行 A"))
        row.addWidget(self._left, 1)
        row.addWidget(QLabel("运行 B"))
        row.addWidget(self._right, 1)
        row.addWidget(swap)
        row.addWidget(refresh)
        layout.addLayout(row)

        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(["指标", "A", "B", "差值", "区间重叠", "样本量"])
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self._table)

        self._diff = QLabel("差异样本")
        self._diff.setStyleSheet("color: #8a93a3;")
        layout.addWidget(self._diff)
        self._diffs = QTableWidget(0, 3)
        self._diffs.setHorizontalHeaderLabels(["样本", "A 结果", "B 结果"])
        self._diffs.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._diffs.verticalHeader().setVisible(False)
        self._diffs.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self._diffs)

        self._left.currentIndexChanged.connect(self._compare)
        self._right.currentIndexChanged.connect(self._compare)
        self.reload()
        return widget

    def reload(self) -> None:
        """填充运行下拉。"""
        run_ids = [summary.run_id for summary in load_runs(self._root) if not summary.problem]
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
            return load_artifact(self._root, run_id)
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
            values = [name, _fmt(value_a), _fmt(value_b), diff, _overlap(ci_a, ci_b), ""]
            for column, text in enumerate(values):
                self._table.setItem(row, column, QTableWidgetItem(text))

        self._render_diffs(left, right)

    def _render_diffs(self, left: RunArtifact, right: RunArtifact) -> None:
        by_key_left = {item.key: item.action for item in left.items}
        by_key_right = {item.key: item.action for item in right.items}

        rows: list[tuple[str, str, str]] = []
        for key in sorted(set(by_key_left) | set(by_key_right)):
            action_a = by_key_left.get(key)
            action_b = by_key_right.get(key)
            blocked_a = action_a is GuardrailAction.BLOCK
            blocked_b = action_b is GuardrailAction.BLOCK
            if blocked_a == blocked_b:
                continue
            rows.append(
                (key, action_a.value if action_a else "—", action_b.value if action_b else "—")
            )

        self._diffs.setRowCount(len(rows))
        for row, (key, a, b) in enumerate(rows):
            for column, text in enumerate((key, a, b)):
                self._diffs.setItem(row, column, QTableWidgetItem(text))
