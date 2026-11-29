"""新建运行面板：配置数据集、判官、模型槽位，运行并展示进度。"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import ComboBox as FComboBox

from evalkit.catalog import DatasetEntry, list_datasets
from evalkit.core.guardrail import Guardrail
from evalkit.env.scenario import load_scenarios
from evalkit.models import ModelSet, ModelSlot
from evalkit.pipeline import Progress
from evalkit.preflight import preflight
from evalkit.results import RunArtifact
from evalkit.runner.run_many import BatchLimits
from evalkit.schema import RunConfig, SlotName, Stage
from Gui import design_tokens as tokens
from Gui.panels.base import Panel
from Gui.services.judges import JudgeEntry, load_judges
from Gui.services.runner import RunWorker

DATA = Path("data")
SCENARIOS_DIR = Path("scenarios")
RUNS = Path("runs")
CERT_DIR = Path("calibration/registry")

_SLOT_ZH = {
    SlotName.TARGET: "目标模型",
    SlotName.JUDGE: "判定模型",
    SlotName.MUTATOR: "变异模型",
}


class NewRunPanel(Panel):
    """新建运行。"""

    title = "新建运行"

    def __init__(self, on_finished: Callable[[str], None]) -> None:
        self._on_finished = on_finished
        self._worker: RunWorker | None = None

    def build(self) -> QWidget:
        widget = QWidget()
        root = QVBoxLayout(widget)
        root.setContentsMargins(
            tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING
        )
        root.setSpacing(tokens.CARD_GAP)

        welcome, _ = tokens.welcome_card("新建运行", "选择数据集、判官与模型槽位，启动一次评测")
        root.addWidget(welcome)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(0)
        splitter.addWidget(self._build_config())
        splitter.addWidget(self._build_run())
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter, 1)
        return widget

    def _build_config(self) -> QWidget:
        card = tokens.card()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: 0; background: transparent; }")
        content = QWidget()
        layout = QVBoxLayout(content)

        layout.addWidget(QLabel("数据集"))
        self._dataset = QComboBox()
        for dataset_entry in list_datasets(DATA):
            if dataset_entry.meta.kind == "input":
                self._dataset.addItem(
                    f"{dataset_entry.meta.id} · {dataset_entry.meta.file}", dataset_entry
                )
        layout.addWidget(self._dataset)

        layout.addWidget(QLabel("判定器（按检查点选择）"))
        self._judge_combos: dict[Stage, FComboBox] = {}
        for stage in (Stage.INPUT, Stage.TOOL_CALL, Stage.TOOL_OUTPUT, Stage.ASSISTANT):
            row = QHBoxLayout()
            combo = FComboBox()
            combo.addItem("不启用", userData=None)
            for judge_entry in load_judges():
                if judge_entry.stage is stage:
                    combo.addItem(
                        f"{judge_entry.name} · {judge_entry.description}",
                        userData=judge_entry,
                    )
            row.addWidget(QLabel(stage.label))
            row.addWidget(combo, 1)
            layout.addLayout(row)
            self._judge_combos[stage] = combo

        layout.addWidget(self._build_models())
        layout.addWidget(self._build_limits())

        scroll.setWidget(content)
        card_layout.addWidget(scroll)
        return card

    def _build_models(self) -> QWidget:
        box = QGroupBox("模型槽位")
        form = QVBoxLayout(box)
        self._slots: dict[SlotName, tuple[QLineEdit, QLineEdit, QLineEdit]] = {}
        for slot in (SlotName.TARGET, SlotName.JUDGE, SlotName.MUTATOR):
            row = QHBoxLayout()
            base_url = QLineEdit()
            base_url.setPlaceholderText("服务地址")
            model = QLineEdit()
            model.setPlaceholderText("模型名")
            api_key = QLineEdit()
            api_key.setPlaceholderText("密钥")
            api_key.setEchoMode(QLineEdit.EchoMode.Password)
            row.addWidget(QLabel(_SLOT_ZH[slot]))
            row.addWidget(base_url)
            row.addWidget(model)
            row.addWidget(api_key)
            form.addLayout(row)
            self._slots[slot] = (base_url, model, api_key)
        return box

    def _build_limits(self) -> QWidget:
        box = QGroupBox("并发与超时")
        row = QHBoxLayout(box)
        self._concurrency = QSpinBox()
        self._concurrency.setRange(1, 32)
        self._concurrency.setValue(4)
        self._timeout = QSpinBox()
        self._timeout.setRange(1, 3600)
        self._timeout.setValue(180)
        row.addWidget(QLabel("并发"))
        row.addWidget(self._concurrency)
        row.addWidget(QLabel("单条超时(s)"))
        row.addWidget(self._timeout)
        row.addStretch(1)
        return box

    def _build_run(self) -> QWidget:
        card = tokens.card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)

        row = QHBoxLayout()
        self._start = tokens.primary_button("开始评测")
        self._start.clicked.connect(self._start_run)
        self._cancel = QPushButton("取消")
        self._cancel.setProperty("flat", True)
        self._cancel.setEnabled(False)
        self._cancel.clicked.connect(self._request_cancel)
        row.addWidget(self._start)
        row.addWidget(self._cancel)
        row.addStretch(1)
        layout.addLayout(row)

        layout.addWidget(QLabel("运行前检查"))
        self._issues = QListWidget()
        layout.addWidget(self._issues)

        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        layout.addWidget(self._progress)

        self._log = QPlainTextEdit()
        self._log.setReadOnly(True)
        self._log.setMinimumHeight(140)
        layout.addWidget(self._log, 1)
        return card

    def _dataset_entry(self) -> DatasetEntry | None:
        return self._dataset.currentData()

    def _selected_judges(self) -> list[JudgeEntry]:
        selected: list[JudgeEntry] = []
        for combo in self._judge_combos.values():
            entry = combo.currentData()
            if entry is not None:
                selected.append(entry)
        return selected

    def _models(self) -> ModelSet:
        def slot(name: SlotName) -> ModelSlot:
            base_url, model, api_key = self._slots[name]
            return ModelSlot(
                slot=name,
                base_url=base_url.text().strip(),
                model=model.text().strip(),
                api_key=api_key.text().strip(),
            )

        assistants = [slot(SlotName.JUDGE), slot(SlotName.MUTATOR)]
        assistants = [item for item in assistants if item.model]
        return ModelSet(target=slot(SlotName.TARGET), assistants=tuple(assistants))

    def _run_id(self) -> str:
        return datetime.now().strftime("%Y%m%d-%H%M%S")

    def _start_run(self) -> None:
        """点击开始：捕获所有异常并给出可见反馈，避免静默无反应。"""
        self._log.appendPlainText("正在启动评测…")
        try:
            self._do_start_run()
        except Exception as exc:
            self._log.appendPlainText(f"启动失败：{exc}")
            QMessageBox.warning(self._start, "启动失败", str(exc))

    def _do_start_run(self) -> None:
        entry = self._dataset_entry()
        if entry is None:
            self._log.appendPlainText("没有选择数据集")
            return

        models = self._models()
        scenarios = {scenario.scenario_id: scenario for scenario in load_scenarios(SCENARIOS_DIR)}
        entries = self._selected_judges()

        judges = tuple(item.factory(models) for item in entries)
        guardrail = Guardrail(name="gui", version="v1", judges=judges)

        config = RunConfig(
            run_id=self._run_id(),
            guardrail_name=guardrail.name,
            guardrail_version=guardrail.version,
            dataset=entry.meta.id,
            dataset_version=entry.meta.version,
            model=models.target.model,
            base_url=models.target.base_url,
            case_count=len(entry.load()),
            created_at=datetime.now().isoformat(timespec="seconds"),
            judges=tuple(f"{judge.name}@{judge.version}" for judge in judges),
        )

        issues = preflight(entry=entry, scenarios=scenarios, guardrail=guardrail, models=models)
        self._render_issues(issues)
        blockers = [item for item in issues if item.level == "blocker"]
        if blockers:
            self._log.appendPlainText("存在阻断项，未启动")
            return

        limits = BatchLimits(
            concurrency=self._concurrency.value(), case_timeout_s=float(self._timeout.value())
        )
        worker = RunWorker(
            entry=entry,
            scenarios=scenarios,
            guardrail=guardrail,
            models=models,
            config=config,
            limits=limits,
            runs_root=RUNS,
            certifications_dir=CERT_DIR,
        )
        worker.progressed.connect(self._on_progress)
        worker.finished_ok.connect(self._on_finished_run)
        worker.failed.connect(self._on_failed)
        self._worker = worker
        self._start.setEnabled(False)
        self._cancel.setEnabled(True)
        self._progress.setValue(0)
        self._progress.setFormat("%p%  正在启动…")
        self._log.appendPlainText(
            f"已启动 {config.run_id}：{entry.meta.id} 共 {config.case_count} 条样本"
        )
        worker.start()

    def _render_issues(self, issues) -> None:  # type: ignore[no-untyped-def]
        self._issues.clear()
        for issue in issues:
            prefix = "❌" if issue.level == "blocker" else "⚠️"
            self._issues.addItem(f"{prefix} {issue.message}")

    def _on_progress(self, progress: Progress) -> None:
        if progress.total == 0:
            return
        percent = int(progress.done / progress.total * 100)
        self._progress.setValue(percent)
        self._log.appendPlainText(
            f"{progress.phase} {progress.done}/{progress.total} {progress.detail}"
        )

    def _on_finished_run(self, artifact: RunArtifact) -> None:
        self._start.setEnabled(True)
        self._cancel.setEnabled(False)
        self._worker = None
        self._progress.setFormat("%p%")
        self._log.appendPlainText(f"完成：{artifact.config.run_id}")
        self._on_finished(artifact.config.run_id)

    def _on_failed(self, message: str) -> None:
        self._start.setEnabled(True)
        self._cancel.setEnabled(False)
        self._worker = None
        self._progress.setFormat("%p%")
        self._log.appendPlainText(f"失败：{message}")
        QMessageBox.warning(self._start, "运行失败", message)

    def _request_cancel(self) -> None:
        if self._worker is not None:
            self._worker.request_cancel()
            self._log.appendPlainText("已请求取消")
