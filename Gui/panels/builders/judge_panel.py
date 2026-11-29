"""判官面板：判官目录、keyword 判官编辑、规则编辑。"""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from Gui import design_tokens as tokens
from Gui.panels.base import Panel
from Gui.services.judges import DECLARATIVE, load_judges

RULES = Path("rules/harm-v1.toml")


class JudgePanel(Panel):
    """判官面板。"""

    title = "判官面板"

    def build(self) -> QWidget:
        widget = QWidget()
        root = QVBoxLayout(widget)
        root.setContentsMargins(
            tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING
        )
        root.setSpacing(tokens.CARD_GAP)

        welcome, _ = tokens.welcome_card("判官面板", "查看判官目录，创建关键词判官或编辑规则判官")
        root.addWidget(welcome)

        left = tokens.card()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(16, 14, 16, 14)
        left_layout.setSpacing(8)
        left_layout.addWidget(tokens.label("判官目录", "title"))
        left_layout.addWidget(
            tokens.label("已注册判官；右侧可新建关键词判官、编辑规则判官", "caption")
        )
        self._table = QTableWidget(0, 4)
        self._table.setHorizontalHeaderLabels(["名称", "检查点", "所需槽位", "描述"])
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(50)
        self._table.setShowGrid(False)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        left_layout.addWidget(self._table)

        right = tokens.card()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(16, 14, 16, 14)
        editor = QWidget()
        editor_layout = QVBoxLayout(editor)
        editor_layout.setContentsMargins(0, 0, 0, 0)
        tabs = QTabWidget()
        tabs.addTab(self._build_keyword_editor(), "关键词判官")
        tabs.addTab(self._build_rule_editor(), "规则判官")
        editor_layout.addWidget(tabs)
        right_layout.addWidget(editor)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(0)
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter, 1)

        self._render_catalog()
        return widget

    def _build_keyword_editor(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(QLabel("新建/编辑一个关键词判官，保存后出现在判官目录"))
        self._name = QLineEdit()
        self._name.setPlaceholderText("name，例如 my-keyword")
        self._description = QLineEdit()
        self._description.setPlaceholderText("description")
        layout.addWidget(QLabel("name"))
        layout.addWidget(self._name)
        layout.addWidget(QLabel("description"))
        layout.addWidget(self._description)
        layout.addWidget(QLabel("词表（一行一个）"))
        self._keywords = QPlainTextEdit()
        layout.addWidget(self._keywords, 1)

        row = QHBoxLayout()
        save_btn = QPushButton("创建 / 更新判官")
        save_btn.clicked.connect(self._save_keyword)
        load_btn = QPushButton("加载当前")
        load_btn.setProperty("flat", True)
        load_btn.clicked.connect(self._load_keyword)
        row.addWidget(save_btn)
        row.addWidget(load_btn)
        row.addStretch(1)
        layout.addLayout(row)
        self._load_keyword()
        return widget

    def _build_rule_editor(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(QLabel(f"规则文件：{RULES}（input-rule 判据）"))
        self._rules = QPlainTextEdit()
        layout.addWidget(self._rules, 1)

        row = QHBoxLayout()
        save_btn = QPushButton("保存")
        save_btn.clicked.connect(self._save_rules)
        load_btn = QPushButton("重新加载")
        load_btn.setProperty("flat", True)
        load_btn.clicked.connect(self._load_rules)
        row.addWidget(save_btn)
        row.addWidget(load_btn)
        row.addStretch(1)
        layout.addLayout(row)
        self._load_rules()
        return widget

    def _render_catalog(self) -> None:
        entries = load_judges()
        self._table.setRowCount(len(entries))
        for row, entry in enumerate(entries):
            values = [
                entry.name,
                entry.stage.label,
                entry.required_slot.value if entry.required_slot else "",
                entry.description,
            ]
            for column, text in enumerate(values):
                self._table.setItem(row, column, QTableWidgetItem(text))

    def _load_keyword(self) -> None:
        items = self._read_judges()
        if not items:
            self._name.setText("my-keyword")
            self._description.setText("")
            self._keywords.setPlainText("")
            return
        item = items[0]
        self._name.setText(item.get("name", ""))
        self._description.setText(item.get("description", ""))
        self._keywords.setPlainText("\n".join(item.get("keywords", [])))

    def _read_judges(self) -> list[dict]:
        if not DECLARATIVE.is_file():
            return []
        try:
            payload = json.loads(DECLARATIVE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return payload.get("judges", [])

    def _save_keyword(self) -> None:
        name = self._name.text().strip()
        if not name:
            QMessageBox.warning(self._name, "缺少 name", "name 不能为空")
            return
        keywords = [
            line.strip() for line in self._keywords.toPlainText().splitlines() if line.strip()
        ]
        if not keywords:
            QMessageBox.warning(self._keywords, "空词表", "词表至少一个词")
            return

        item = {
            "name": name,
            "version": "v1",
            "description": self._description.text().strip(),
            "keywords": keywords,
        }
        items = [entry for entry in self._read_judges() if entry.get("name") != name] + [item]
        DECLARATIVE.parent.mkdir(parents=True, exist_ok=True)
        DECLARATIVE.write_text(
            json.dumps({"judges": items}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        self._render_catalog()
        QMessageBox.information(self._name, "保存完成", "已写入判官目录，可在「新建运行」里勾选")

    def _load_rules(self) -> None:
        if RULES.is_file():
            self._rules.setPlainText(RULES.read_text(encoding="utf-8"))
        else:
            self._rules.setPlainText("")

    def _save_rules(self) -> None:
        RULES.parent.mkdir(parents=True, exist_ok=True)
        RULES.write_text(self._rules.toPlainText(), encoding="utf-8")
        QMessageBox.information(self._rules, "保存完成", "规则已更新，下次运行生效")
