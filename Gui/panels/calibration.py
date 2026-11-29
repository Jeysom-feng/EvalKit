"""校准面板：判官档案列表与从运行触发校准。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from evalkit.calibration import calibrate, certify, fill_from_run, load_labels, save_certification
from evalkit.schema import Certification
from Gui.panels.base import Panel
from Gui.services.loader import load_artifact, load_runs

LABELS = Path("data/calibration/v1/labels.jsonl")
REGISTRY = Path("calibration/registry")


def _kappa(value: float | None) -> str:
    return "—" if value is None else f"{value:.2f}"


class CalibrationPanel(Panel):
    """校准。"""

    title = "校准"

    def __init__(self, runs_root: Path = Path("runs")) -> None:
        self._runs_root = runs_root

    def build(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        row = QHBoxLayout()
        self._run = QComboBox()
        self._run.setMinimumWidth(220)
        run_btn = QPushButton("从该运行校准")
        run_btn.clicked.connect(self._calibrate_from_run)
        refresh = QPushButton("刷新档案")
        refresh.setProperty("flat", True)
        refresh.clicked.connect(self.reload)
        row.addWidget(QLabel("运行"))
        row.addWidget(self._run, 1)
        row.addWidget(run_btn)
        row.addWidget(refresh)
        layout.addLayout(row)

        hint = QLabel(f"标注文件：{LABELS}")
        hint.setStyleSheet("color: #8a93a3;")
        layout.addWidget(hint)

        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(
            ["judge@version", "检查点", "kappa", "一致率", "状态", "样本"]
        )
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self._table)

        self.reload()
        return widget

    def reload(self) -> None:
        """填充运行下拉与档案表。"""
        run_ids = [summary.run_id for summary in load_runs(self._runs_root) if not summary.problem]
        self._run.clear()
        self._run.addItems(run_ids)
        self._render_certifications()

    def _render_certifications(self) -> None:
        self._table.setRowCount(0)
        if not REGISTRY.is_dir():
            return

        files = sorted(REGISTRY.glob("*.json"))
        for row, path in enumerate(files):
            try:
                certification = Certification.model_validate_json(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            values = [
                f"{certification.judge}@{certification.version}",
                certification.stage.label,
                _kappa(certification.kappa),
                "—" if certification.accuracy is None else f"{certification.accuracy:.1%}",
                certification.label,
                str(certification.labeled),
            ]
            self._table.insertRow(row)
            for column, text in enumerate(values):
                self._table.setItem(row, column, QTableWidgetItem(text))

    def _calibrate_from_run(self) -> None:
        run_id = self._run.currentText()
        if not run_id:
            return
        if not LABELS.is_file():
            QMessageBox.warning(self._run, "缺少标注", f"标注文件不存在：{LABELS}")
            return

        try:
            artifact = load_artifact(self._runs_root, run_id)
            records = fill_from_run(load_labels(LABELS), self._runs_root / run_id)
        except Exception as exc:
            QMessageBox.critical(self._run, "校准失败", str(exc))
            return

        version_by_judge = {
            item.split("@")[0]: item.split("@")[1] for item in artifact.config.judges if "@" in item
        }
        reports = calibrate(records, resamples=200)
        for report in reports:
            version = version_by_judge.get(report.judge, "v0")
            certification = certify(report, version=version, dataset=artifact.config.dataset)
            save_certification(REGISTRY, certification)

        self._render_certifications()
        QMessageBox.information(self._run, "完成", f"已更新 {len(reports)} 份判官档案")
