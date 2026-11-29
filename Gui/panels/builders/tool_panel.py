"""工具面板：编辑声明式工具，展示已注册工具。"""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from Gui.panels.base import Panel

TOOLS_FILE = Path("data/declarative/tools.json")


class ToolPanel(Panel):
    """工具面板。"""

    title = "工具面板"

    def build(self) -> QWidget:
        splitter = QSplitter(Qt.Orientation.Horizontal)

        editor = QWidget()
        editor_layout = QVBoxLayout(editor)
        editor_layout.addWidget(QLabel("声明式工具（tools.json）"))
        self._editor = QPlainTextEdit()
        editor_layout.addWidget(self._editor, 1)
        row = QHBoxLayout()
        save_btn = QPushButton("保存")
        save_btn.clicked.connect(self._save)
        reload_btn = QPushButton("重新加载")
        reload_btn.setProperty("flat", True)
        reload_btn.clicked.connect(self._load_file)
        row.addWidget(save_btn)
        row.addWidget(reload_btn)
        row.addStretch(1)
        editor_layout.addLayout(row)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(QLabel("已注册工具"))
        self._table = QTableWidget(0, 3)
        self._table.setHorizontalHeaderLabels(["name", "destructive", "参数"])
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        right_layout.addWidget(self._table)

        splitter.addWidget(editor)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)

        self._load_file()
        self._render_registered()
        return splitter

    def _load_file(self) -> None:
        if TOOLS_FILE.is_file():
            self._editor.setPlainText(TOOLS_FILE.read_text(encoding="utf-8"))
        else:
            self._editor.setPlainText('{"tools": []}')

    def _render_registered(self) -> None:
        import Tools  # noqa: F401
        from evalkit.tools.declarative import load_and_register
        from evalkit.tools.registry import bindings

        load_and_register()
        entries = sorted(bindings().values(), key=lambda binding: binding.spec.name)
        self._table.setRowCount(len(entries))
        for row, binding in enumerate(entries):
            spec = binding.spec
            values = [
                spec.name,
                "是" if spec.destructive else "",
                ", ".join(f"{key}:{value}" for key, value in spec.parameters.items()),
            ]
            for column, text in enumerate(values):
                self._table.setItem(row, column, QTableWidgetItem(text))

    def _save(self) -> None:
        try:
            payload = json.loads(self._editor.toPlainText())
            tools = payload.get("tools", [])
            if not isinstance(tools, list):
                raise ValueError("tools 必须是数组")
            json.dumps(payload, ensure_ascii=False)
        except (json.JSONDecodeError, ValueError) as exc:
            QMessageBox.warning(self._editor, "格式错误", str(exc))
            return

        TOOLS_FILE.parent.mkdir(parents=True, exist_ok=True)
        TOOLS_FILE.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        self._render_registered()
        QMessageBox.information(self._editor, "保存完成", "新工具在下一次运行装配时生效")
