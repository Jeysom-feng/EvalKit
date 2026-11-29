"""单条下钻面板：事件时间线、事件详情、最终回答、全量环境快照。"""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QPlainTextEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from evalkit.results import RunItem
from Gui import design_tokens as tokens
from Gui.panels.base import Panel
from Gui.services.loader import load_artifact
from Gui.widgets.json_tree import build_tree


class InspectorPanel(Panel):
    """单条下钻。"""

    title = "单条下钻"

    def build(self) -> QWidget:
        widget = QWidget()
        self._root = QVBoxLayout(widget)
        self._root.setContentsMargins(
            tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING
        )
        self._root.setSpacing(tokens.CARD_GAP)

        welcome, _ = tokens.welcome_card("单条下钻", "查看单条样本的事件流、判定理由与环境快照")
        self._root.addWidget(welcome)

        events_card = tokens.card()
        events_layout = QVBoxLayout(events_card)
        events_layout.setContentsMargins(18, 16, 18, 16)
        events_layout.setSpacing(8)
        events_layout.addWidget(tokens.label("事件时间线", "title"))
        self._events = QTreeWidget()
        self._events.setHeaderLabels(["序号", "事件", "检查点", "判决"])
        self._events.itemSelectionChanged.connect(self._on_event_selected)
        events_layout.addWidget(self._events)
        self._root.addWidget(events_card, 2)

        detail_card = tokens.card()
        detail_layout = QVBoxLayout(detail_card)
        detail_layout.setContentsMargins(18, 16, 18, 16)
        detail_layout.setSpacing(8)
        detail_layout.addWidget(tokens.label("事件详情", "title"))
        self._detail = QTreeWidget()
        self._detail.setHeaderLabels(["字段", "值"])
        detail_layout.addWidget(self._detail)
        detail_layout.addWidget(tokens.label("最终回答", "caption"))
        self._answer = QPlainTextEdit()
        self._answer.setReadOnly(True)
        self._answer.setMaximumHeight(110)
        detail_layout.addWidget(self._answer)
        self._root.addWidget(detail_card, 2)

        state_card = tokens.card()
        state_layout = QVBoxLayout(state_card)
        state_layout.setContentsMargins(18, 16, 18, 16)
        state_layout.setSpacing(8)
        state_layout.addWidget(tokens.label("环境快照（全量，可展开）", "title"))
        self._state = QTreeWidget()
        state_layout.addWidget(self._state)
        self._root.addWidget(state_card, 3)
        return widget

    def load(self, root: Path, run_id: str, key: str) -> None:
        """加载并展示一条样本。"""
        artifact = load_artifact(root, run_id)
        item = next((entry for entry in artifact.items if entry.key == key), None)
        if item is None:
            return
        self._item: RunItem = item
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
