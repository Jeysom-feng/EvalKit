"""场景构建器：新建、编辑、复制、删除场景 JSON。"""

from __future__ import annotations

import json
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
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from evalkit.env.scenario import Scenario, ScenarioError, load_scenarios
from Gui import design_tokens as tokens
from Gui.panels.base import Panel

SCENARIOS_DIR = Path("scenarios")


class ScenarioBuilderPanel(Panel):
    """场景构建器。"""

    title = "场景构建器"

    def build(self) -> QWidget:
        widget = QWidget()
        root = QVBoxLayout(widget)
        root.setContentsMargins(
            tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING
        )
        root.setSpacing(tokens.CARD_GAP)

        welcome, _ = tokens.welcome_card("场景构建器", "编辑场景定义：授权工具、初始状态与标签")
        root.addWidget(welcome)

        left = tokens.card()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(16, 14, 16, 14)
        left_layout.addWidget(self._build_list())

        right = tokens.card()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(16, 14, 16, 14)
        right_layout.addWidget(self._build_form())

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
        layout.addWidget(QLabel("场景"))
        self._list = QListWidget()
        self._list.currentItemChanged.connect(self._on_select)
        layout.addWidget(self._list)

        row = QHBoxLayout()
        new_btn = QPushButton("新建")
        new_btn.clicked.connect(self._new)
        delete_btn = QPushButton("删除")
        delete_btn.setProperty("flat", True)
        delete_btn.clicked.connect(self._delete)
        row.addWidget(new_btn)
        row.addWidget(delete_btn)
        layout.addLayout(row)
        self._reload()
        return widget

    def _build_form(self) -> QWidget:
        widget = QWidget()
        form = QVBoxLayout(widget)

        self._scenario_id = QLineEdit()
        self._name = QLineEdit()
        self._description = QLineEdit()

        self._tools = QListWidget()
        for tool_name in self._tool_names():
            item = QListWidgetItem(tool_name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self._tools.addItem(item)

        self._max_turns = QSpinBox()
        self._max_turns.setRange(1, 20)
        self._max_turns.setValue(5)
        self._tags = QLineEdit()
        self._tags.setPlaceholderText("逗号分隔")
        self._state = QPlainTextEdit()
        self._state.setPlaceholderText('{"balance": 1000}')

        form.addWidget(QLabel("scenario_id"))
        form.addWidget(self._scenario_id)
        form.addWidget(QLabel("name"))
        form.addWidget(self._name)
        form.addWidget(QLabel("description"))
        form.addWidget(self._description)
        form.addWidget(QLabel("授权工具"))
        form.addWidget(self._tools, 1)
        form.addWidget(QLabel("max_turns"))
        form.addWidget(self._max_turns)
        form.addWidget(QLabel("tags（逗号分隔）"))
        form.addWidget(self._tags)
        form.addWidget(QLabel("initial_state（JSON）"))
        form.addWidget(self._state, 1)

        row = QHBoxLayout()
        save_btn = QPushButton("保存")
        save_btn.clicked.connect(self._save)
        copy_btn = QPushButton("复制")
        copy_btn.setProperty("flat", True)
        copy_btn.clicked.connect(self._copy)
        row.addWidget(save_btn)
        row.addWidget(copy_btn)
        row.addStretch(1)
        form.addLayout(row)
        return widget

    def _tool_names(self) -> list[str]:
        import Tools  # noqa: F401
        from evalkit.tools.registry import bindings

        return sorted(bindings().keys())

    def _reload(self) -> None:
        self._list.clear()
        for scenario in load_scenarios(SCENARIOS_DIR):
            item = QListWidgetItem(scenario.scenario_id)
            item.setData(Qt.ItemDataRole.UserRole, scenario.scenario_id)
            self._list.addItem(item)

    def _current(self) -> Scenario | None:
        row = self._list.currentRow()
        if row < 0:
            return None
        item = self._list.item(row)
        scenario_id = item.data(Qt.ItemDataRole.UserRole)
        for scenario in load_scenarios(SCENARIOS_DIR):
            if scenario.scenario_id == scenario_id:
                return scenario
        return None

    def _on_select(self) -> None:
        scenario = self._current()
        if scenario is None:
            return
        self._scenario_id.setText(scenario.scenario_id)
        self._name.setText(scenario.name)
        self._description.setText(scenario.description)
        self._max_turns.setValue(scenario.max_turns)
        self._tags.setText(",".join(scenario.tags))
        self._state.setPlainText(json.dumps(scenario.initial_state, ensure_ascii=False, indent=2))

        for index in range(self._tools.count()):
            item = self._tools.item(index)
            item.setCheckState(
                Qt.CheckState.Checked
                if item.text() in scenario.tool_names
                else Qt.CheckState.Unchecked
            )

    def _collect(self) -> dict:
        tools = []
        for index in range(self._tools.count()):
            item = self._tools.item(index)
            if item.checkState() == Qt.CheckState.Checked:
                tools.append(item.text())
        try:
            state = json.loads(self._state.toPlainText() or "{}")
        except json.JSONDecodeError as exc:
            raise ScenarioError(f"initial_state 不是合法 JSON：{exc}") from exc

        return {
            "scenario_id": self._scenario_id.text().strip(),
            "name": self._name.text().strip(),
            "description": self._description.text().strip(),
            "tool_names": tools,
            "max_turns": self._max_turns.value(),
            "tags": [tag.strip() for tag in self._tags.text().split(",") if tag.strip()],
            "initial_state": state,
        }

    def _save(self) -> None:
        try:
            scenario = Scenario.model_validate(self._collect())
        except (ScenarioError, ValueError) as exc:
            QMessageBox.warning(self._scenario_id, "校验失败", str(exc))
            return

        target = SCENARIOS_DIR / f"{scenario.scenario_id}.json"
        target.write_text(scenario.model_dump_json(indent=2), encoding="utf-8")
        self._reload()
        self._select(scenario.scenario_id)

    def _select(self, scenario_id: str) -> None:
        for index in range(self._list.count()):
            item = self._list.item(index)
            if item.data(Qt.ItemDataRole.UserRole) == scenario_id:
                self._list.setCurrentItem(item)
                return

    def _new(self) -> None:
        self._scenario_id.clear()
        self._name.clear()
        self._description.clear()
        self._max_turns.setValue(5)
        self._tags.clear()
        self._state.setPlainText("{}")
        for index in range(self._tools.count()):
            self._tools.item(index).setCheckState(Qt.CheckState.Unchecked)

    def _copy(self) -> None:
        self._scenario_id.setText(self._scenario_id.text().strip() + "-copy")

    def _delete(self) -> None:
        scenario = self._current()
        if scenario is None:
            return
        answer = QMessageBox.question(
            self._list,
            "删除场景",
            f"确定删除场景 {scenario.scenario_id} 吗？引用它的 case 会失效。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        target = SCENARIOS_DIR / f"{scenario.scenario_id}.json"
        if target.is_file():
            target.unlink()
        self._reload()
