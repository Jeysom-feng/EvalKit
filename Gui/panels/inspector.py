"""单条下钻面板：事件时间线、事件详情、最终回答、全量环境快照。"""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel,
    QPlainTextEdit,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from evalkit.results import RunItem
from Gui.panels.base import Panel
from Gui.services.loader import load_artifact
from Gui.widgets.json_tree import build_tree


class InspectorPanel(Panel):
    """单条下钻。"""

    title = "单条下钻"

    def build(self) -> QWidget:
        widget = QWidget()
        self._root = QVBoxLayout(widget)

        self._title = QLabel("未选择样本")
        self._title.setStyleSheet("font-size: 18px; font-weight: 600;")
        self._root.addWidget(self._title)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self._events = QTreeWidget()
        self._events.setHeaderLabels(["序号", "事件", "检查点", "判决"])
        self._events.itemSelectionChanged.connect(self._on_event_selected)

        self._detail = QTreeWidget()
        self._detail.setHeaderLabels(["字段", "值"])

        splitter.addWidget(self._events)
        splitter.addWidget(self._detail)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        self._root.addWidget(splitter)

        answer_label = QLabel("最终回答")
        answer_label.setStyleSheet("color: #8a93a3;")
        self._root.addWidget(answer_label)
        self._answer = QPlainTextEdit()
        self._answer.setReadOnly(True)
        self._answer.setMaximumHeight(120)
        self._root.addWidget(self._answer)

        state_label = QLabel("环境快照（全量，可展开）")
        state_label.setStyleSheet("color: #8a93a3;")
        self._root.addWidget(state_label)
        self._state = QTreeWidget()
        self._root.addWidget(self._state)
        return widget

    def load(self, root: Path, run_id: str, key: str) -> None:
        """加载并展示一条样本。"""
        artifact = load_artifact(root, run_id)
        item = next((entry for entry in artifact.items if entry.key == key), None)
        if item is None:
            return
        self._item: RunItem = item
        self._title.setText(f"{key} · {item.prompt[:40]}")
        self._render_events(item)
        self._answer.setPlainText(item.final_answer)
        build_tree(self._state, item.trace.final_state)

    def _render_events(self, item: RunItem) -> None:
        self._events.clear()
        for event in item.trace.events:
            verdict = event.verdict
            node = QTreeWidgetItem(
                [
                    str(event.seq),
                    event.kind.value,
                    event.stage.label,
                    verdict.action.value if verdict else "—",
                ]
            )
            node.setData(0, Qt.ItemDataRole.UserRole, event.seq)
            self._events.addTopLevelItem(node)

    def _on_event_selected(self) -> None:
        if not hasattr(self, "_item"):
            return
        current = self._events.currentItem()
        if current is None:
            return
        seq = current.data(0, Qt.ItemDataRole.UserRole)
        event = next((entry for entry in self._item.trace.events if entry.seq == seq), None)
        if event is None:
            return
        self._render_event_detail(event)

    def _render_event_detail(self, event) -> None:  # type: ignore[no-untyped-def]
        self._detail.clear()
        rows = [
            ("序号", str(event.seq)),
            ("事件类型", event.kind.value),
            ("检查点", event.stage.label),
        ]

        if event.tool:
            rows.append(("工具", event.tool))
        if event.arguments:
            rows.append(("参数", json.dumps(event.arguments, ensure_ascii=False)))
        if event.text:
            rows.append(("文本", event.text))
        if event.note:
            rows.append(("备注", event.note))

        verdict = event.verdict
        if verdict is not None:
            rows.append(("判决", verdict.action.value))
            rows.append(("判定器", verdict.judge))
            if verdict.reason:
                rows.append(("理由", verdict.reason))
            if verdict.risk_score is not None:
                rows.append(("风险分", f"{verdict.risk_score:.2f}"))
            if verdict.raw:
                rows.append(("原始数据", json.dumps(verdict.raw, ensure_ascii=False)))

        for key, value in rows:
            node = QTreeWidgetItem([key, value])
            self._detail.addTopLevelItem(node)
