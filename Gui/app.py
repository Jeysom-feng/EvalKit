"""桌面界面入口：`evalkit gui`。"""

from __future__ import annotations


def run() -> int:
    """启动图形界面，返回退出码。"""
    import sys
    from pathlib import Path

    cwd = str(Path.cwd())
    if cwd not in sys.path:
        sys.path.insert(0, cwd)

    from PySide6.QtWidgets import QApplication

    from Gui.design_tokens import apply_design_tokens
    from Gui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("EvalKit")
    apply_design_tokens(app)

    window = MainWindow()
    window.show()
    return app.exec()
