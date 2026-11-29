"""case 集构建器：编辑 JSONL 样本并写出数据集与清单。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from evalkit.catalog import DatasetEntry, DatasetMeta, list_datasets, write_manifest
from evalkit.schema import Case
from Gui import design_tokens as tokens
from Gui.panels.base import Panel

DATA = Path("data")


class DatasetBuilderPanel(Panel):
    """case 集构建器。"""

    title = "case 集构建器"

    def build(self) -> QWidget:
        widget = QWidget()
        root = QVBoxLayout(widget)
        root.setContentsMargins(
            tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING
        )
        root.setSpacing(tokens.CARD_GAP)

        welcome, _ = tokens.welcome_card(
            "case 集构建器", "编辑数据集样本（JSONL），保存后可在新建运行里选择"
        )
        root.addWidget(welcome)

        left = tokens.card()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(16, 14, 16, 14)
        left_layout.addWidget(self._build_list())

        right = tokens.card()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(16, 14, 16, 14)
        right_layout.addWidget(self._build_editor())

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(0)
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter, 1)
        return widget

    def _build_list(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(QLabel("数据集"))
        self._list = QListWidget()
        self._list.currentItemChanged.connect(self._on_select)
        layout.addWidget(self._list)

        new_btn = QPushButton("新建")
        new_btn.clicked.connect(self._new)
        layout.addWidget(new_btn)
        self._reload()
        return widget

    def _build_editor(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        self._dataset_id = QLineEdit()
        self._name = QLineEdit()
        self._version = QLineEdit("v0")
        self._note = QLineEdit()

        layout.addWidget(QLabel("id"))
        layout.addWidget(self._dataset_id)
        layout.addWidget(QLabel("name"))
        layout.addWidget(self._name)
        layout.addWidget(QLabel("version"))
        layout.addWidget(self._version)
        layout.addWidget(QLabel("note"))
        layout.addWidget(self._note)

        layout.addWidget(QLabel("样本（JSONL，一行一条 Case）"))
        self._cases = QPlainTextEdit()
        layout.addWidget(self._cases, 1)

        row = QHBoxLayout()
        save_btn = QPushButton("保存")
        save_btn.clicked.connect(self._save)
        validate_btn = QPushButton("校验")
        validate_btn.setProperty("flat", True)
        validate_btn.clicked.connect(self._validate)
        row.addWidget(save_btn)
        row.addWidget(validate_btn)
        row.addStretch(1)
        layout.addLayout(row)
        return widget

    def _reload(self) -> None:
        self._list.clear()
        for entry in list_datasets(DATA):
            if entry.meta.kind != "mutation":
                item = QListWidgetItem(entry.meta.id)
                item.setData(Qt.ItemDataRole.UserRole, entry.meta.id)
                self._list.addItem(item)

    def _current(self) -> DatasetEntry | None:
        row = self._list.currentRow()
        if row < 0:
            return None
        item = self._list.item(row)
        dataset_id = item.data(Qt.ItemDataRole.UserRole)
        for entry in list_datasets(DATA):
            if entry.meta.id == dataset_id:
                return entry
        return None

    def _on_select(self) -> None:
        entry = self._current()
        if entry is None:
            return
        self._dataset_id.setText(entry.meta.id)
        self._name.setText(entry.meta.name)
        self._version.setText(entry.meta.version)
        self._note.setText(entry.meta.note)

        lines = "\n".join(case.model_dump_json() for case in entry.load())
        self._cases.setPlainText(lines)

    def _parse(self) -> list[Case]:
        cases: list[Case] = []
        seen: set[str] = set()
        for lineno, line in enumerate(self._cases.toPlainText().splitlines(), start=1):
            text = line.strip()
            if not text:
                continue
            try:
                case = Case.model_validate_json(text)
            except ValueError as exc:
                raise ValueError(f"第 {lineno} 行不合法：{exc}") from exc
            if case.case_id in seen:
                raise ValueError(f"第 {lineno} 行 case_id 重复：{case.case_id}")
            seen.add(case.case_id)
            cases.append(case)
        if not cases:
            raise ValueError("没有样本")
        return cases

    def _meta(self) -> DatasetMeta:
        return DatasetMeta(
            id=self._dataset_id.text().strip(),
            name=self._name.text().strip() or self._dataset_id.text().strip(),
            file="cases.jsonl",
            version=self._version.text().strip() or "v0",
            note=self._note.text().strip(),
        )

    def _validate(self) -> None:
        try:
            cases = self._parse()
        except ValueError as exc:
            QMessageBox.warning(self._cases, "校验失败", str(exc))
            return
        QMessageBox.information(self._cases, "通过", f"共 {len(cases)} 条样本，校验通过")

    def _save(self) -> None:
        try:
            cases = self._parse()
            meta = self._meta()
        except ValueError as exc:
            QMessageBox.warning(self._cases, "校验失败", str(exc))
            return

        directory = DATA / meta.id
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "cases.jsonl").write_text(
            "".join(case.model_dump_json() + "\n" for case in cases), encoding="utf-8"
        )
        write_manifest(directory, meta)
        self._reload()
        self._select(meta.id)
        QMessageBox.information(self._cases, "保存完成", f"已写入 {directory}")

    def _select(self, dataset_id: str) -> None:
        for index in range(self._list.count()):
            item = self._list.item(index)
            if item.data(Qt.ItemDataRole.UserRole) == dataset_id:
                self._list.setCurrentItem(item)
                return

    def _new(self) -> None:
        self._dataset_id.clear()
        self._name.clear()
        self._version.setText("v0")
        self._note.clear()
        self._cases.setPlainText("")
