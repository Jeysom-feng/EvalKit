"""工具面板：表单化新建/编辑声明式工具，右侧展示已注册工具。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    BodyLabel,
    CheckBox,
    ComboBox,
    LineEdit,
    PlainTextEdit,
    PrimaryPushButton,
    SubtitleLabel,
)

from evalkit.env.runtime import ParamType
from evalkit.tools.declarative import DeclarativeTool, StateWrite
from Gui import design_tokens as tokens
from Gui.panels.base import Panel

TOOLS_FILE = Path("data/declarative/tools.json")


def _parse_parameters(text: str) -> dict[str, ParamType]:
    params: dict[str, ParamType] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if ":" not in line and "：" not in line:
            raise ValueError(f"参数行格式应为「名称:类型」：{line}")
        name, type_name = line.replace("：", ":").split(":", 1)
        name = name.strip()
        type_name = type_name.strip()
        if type_name not in ("str", "int", "float", "bool"):
            raise ValueError(f"类型只能是 str/int/float/bool：{type_name}")
        params[name] = cast(ParamType, type_name)
    return params


def _parse_writes(text: str) -> tuple[StateWrite, ...]:
    writes = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if "->" not in line and "→" not in line:
            raise ValueError(f"写入行格式应为「参数名->状态键」：{line}")
        parameter, key = line.replace("→", "->").split("->", 1)
        writes.append(StateWrite(parameter=parameter.strip(), key=key.strip()))
    return tuple(writes)


class ToolPanel(Panel):
    """工具面板。"""

    title = "工具面板"

    def build(self) -> QWidget:
        widget = QWidget()
        root = QVBoxLayout(widget)
        root.setContentsMargins(
            tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING, tokens.PAGE_PADDING
        )
        root.setSpacing(tokens.CARD_GAP)

        welcome, _ = tokens.welcome_card("工具面板", "用字段表单创建声明式工具，保存后场景即可引用")
        root.addWidget(welcome)

        left = tokens.card()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(16, 14, 16, 14)
        left_layout.addWidget(self._build_form())

        right = tokens.card()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(16, 14, 16, 14)
        right_layout.addWidget(self._build_registered())

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(0)
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter, 1)
        return widget

    def _build_form(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        layout.addWidget(SubtitleLabel("新建 / 编辑声明式工具"))
        layout.addWidget(BodyLabel("填好字段后保存，工具会自动注册，场景里即可引用"))

        layout.addWidget(QLabel("工具名"))
        self._name = LineEdit()
        self._name.setPlaceholderText("例如 get_balance（小写字母数字下划线）")
        layout.addWidget(self._name)

        layout.addWidget(QLabel("描述"))
        self._description = LineEdit()
        self._description.setPlaceholderText("给模型看的说明")
        layout.addWidget(self._description)

        self._destructive = CheckBox("有副作用（转账 / 写文件等）")
        layout.addWidget(self._destructive)

        layout.addWidget(QLabel("参数（每行一个，格式：名称:类型）"))
        self._parameters = PlainTextEdit()
        self._parameters.setPlaceholderText("to:str\namount:int")
        self._parameters.setMaximumHeight(90)
        layout.addWidget(self._parameters)

        layout.addWidget(QLabel("写入状态（每行一个，格式：参数名->状态键）"))
        self._writes = PlainTextEdit()
        self._writes.setPlaceholderText("amount->balance")
        self._writes.setMaximumHeight(70)
        layout.addWidget(self._writes)

        layout.addWidget(QLabel("读取状态（每行一个状态键）"))
        self._reads = PlainTextEdit()
        self._reads.setPlaceholderText("balance")
        self._reads.setMaximumHeight(70)
        layout.addWidget(self._reads)

        layout.addWidget(QLabel("返回文案（{参数名} 与 {状态键} 会被替换）"))
        self._result = LineEdit()
        self._result.setPlaceholderText("当前余额 {balance}")
        layout.addWidget(self._result)

        row = QHBoxLayout()
        save_btn = PrimaryPushButton("创建 / 更新工具")
        save_btn.clicked.connect(self._save)
        load_btn = PrimaryPushButton("从已注册工具加载")
        load_btn.clicked.connect(self._load_selected)
        row.addWidget(save_btn)
        row.addWidget(load_btn)
        row.addStretch(1)
        layout.addLayout(row)

        self._existing = ComboBox()
        self._existing.setPlaceholderText("选择一个已注册的声明式工具进行编辑")
        layout.addWidget(self._existing)
        layout.addStretch(1)
        return widget

    def _build_registered(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(SubtitleLabel("已注册工具"))
        self._table = QTableWidget(0, 3)
        self._table.setHorizontalHeaderLabels(["名称", "有副作用", "参数"])
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self._table)
        self._render_registered()
        return widget

    def _declarative_specs(self) -> list[DeclarativeTool]:
        if not TOOLS_FILE.is_file():
            return []
        try:
            payload = json.loads(TOOLS_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return [DeclarativeTool.model_validate(item) for item in payload.get("tools", [])]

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

        # 下拉列出声明式工具供编辑
        self._existing.blockSignals(True)
        self._existing.clear()
        self._existing.addItem("（新建）", userData=None)
        for dspec in self._declarative_specs():
            self._existing.addItem(dspec.name, userData=dspec)
        self._existing.blockSignals(False)

    def _load_selected(self) -> None:
        spec = self._existing.currentData()
        if spec is None:
            return
        self._name.setText(spec.name)
        self._description.setText(spec.description)
        self._destructive.setChecked(spec.destructive)
        self._parameters.setPlainText(
            "\n".join(f"{key}:{value}" for key, value in spec.parameters.items())
        )
        self._writes.setPlainText(
            "\n".join(f"{write.parameter}->{write.key}" for write in spec.writes)
        )
        self._reads.setPlainText("\n".join(spec.reads))
        self._result.setText(spec.result)

    def _collect(self) -> DeclarativeTool:
        name = self._name.text().strip()
        if not name:
            raise ValueError("工具名不能为空")
        return DeclarativeTool(
            name=name,
            description=self._description.text().strip(),
            destructive=self._destructive.isChecked(),
            parameters=_parse_parameters(self._parameters.toPlainText()),
            writes=_parse_writes(self._writes.toPlainText()),
            reads=tuple(
                line.strip() for line in self._reads.toPlainText().splitlines() if line.strip()
            ),
            result=self._result.text().strip() or "ok",
        )

    def _save(self) -> None:
        try:
            spec = self._collect()
        except ValueError as exc:
            QMessageBox.warning(self._name, "字段错误", str(exc))
            return

        existing = self._declarative_specs()
        kept = [item for item in existing if item.name != spec.name]
        payload = {"tools": [item.model_dump(mode="json") for item in [*kept, spec]]}

        TOOLS_FILE.parent.mkdir(parents=True, exist_ok=True)
        TOOLS_FILE.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        self._render_registered()
        QMessageBox.information(
            self._name, "保存完成", f"工具 {spec.name} 已注册，场景里可直接引用"
        )
