"""GUI 自测：用真实鼠标事件验证所有关键按钮的点击链路。

用法（需要本机图形环境，或 offscreen）：
    QT_QPA_PLATFORM=offscreen python scripts/self_test_gui.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from evalkit.schema import SlotName
from Gui.design_tokens import apply_design_tokens
from Gui.main_window import MainWindow
from Gui.panels.new_run import NewRunPanel


def main() -> int:
    app = QApplication([])
    apply_design_tokens(app)
    window = MainWindow()
    window.show()
    QTest.qWait(300)

    failures: list[str] = []

    def check(name: str, ok: bool) -> None:
        print(f"{'OK  ' if ok else 'FAIL'} {name}")
        if not ok:
            failures.append(name)

    # 分段按钮
    for name, button in window._seg_buttons.items():
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        QTest.qWait(40)
        check(f"分段切到 {name}", window._group == name)

    # 导航按钮（两组）
    for group in ("评测", "构建"):
        window._switch_group(group)
        QTest.qWait(40)
        for name, button in list(window._nav_buttons.items()):
            QTest.mouseClick(button, Qt.MouseButton.LeftButton)
            QTest.qWait(40)
            current_widget = window._stack.currentWidget()
            current = current_widget.objectName() if current_widget is not None else ""
            check(f"{group}导航 {name}", current == name)

    # 开始评测按钮：点击后即时反馈
    panel = NewRunPanel(on_finished=lambda rid: None)
    _panel_widget = panel.build()
    base_url, model, _api_key = panel._slots[SlotName.TARGET]
    base_url.setText("http://127.0.0.1:11434/v1")
    model.setText("qwen2.5:7b")
    panel._start.click()
    log = panel._log.toPlainText()
    check("开始评测即时写日志", "正在启动评测" in log and "已启动" in log)
    check("开始后按钮禁用", not panel._start.isEnabled())
    if panel._worker is not None:
        panel._worker.request_cancel()
        panel._worker.wait(3000)

    print("----")
    if failures:
        print("失败项:", failures)
        return 1
    print("全部按钮点击链路正常")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
