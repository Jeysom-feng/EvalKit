"""把 JsonValue 递归渲染成 QTreeWidget 树。"""

from __future__ import annotations

from pydantic import JsonValue
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem


def _fill(item: QTreeWidgetItem, key: str, value: JsonValue) -> None:
    """递归展开一个 JsonValue。"""
    if isinstance(value, dict):
        for child_key, child_value in value.items():
            child = QTreeWidgetItem([str(child_key)])
            _fill(child, str(child_key), child_value)
            item.addChild(child)
    elif isinstance(value, list):
        for index, child_value in enumerate(value):
            child = QTreeWidgetItem([f"[{index}]"])
            _fill(child, str(index), child_value)
            item.addChild(child)
    else:
        item.setText(1, "" if value is None else str(value))


def build_tree(tree: QTreeWidget, payload: dict[str, JsonValue]) -> None:
    """把整个快照填进树，键在第一列，标量值在第二列。"""
    tree.clear()
    tree.setHeaderLabels(["键", "值"])
    for key, value in payload.items():
        item = QTreeWidgetItem([key])
        _fill(item, key, value)
        tree.addTopLevelItem(item)
    tree.expandToDepth(1)
