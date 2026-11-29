"""界面主题：深色为主，浅色可切换。"""

from __future__ import annotations

from PySide6.QtWidgets import QApplication

_DARK = """
QWidget { background: #16181d; color: #d7dae0; font-size: 13px; }
QTreeWidget, QListWidget, QTableView, QTableWidget {
    background: #1d2026; alternate-background-color: #20242c;
    border: 1px solid #2a2e38; border-radius: 6px; outline: 0;
}
QTreeWidget::item, QListWidget::item { padding: 6px 8px; }
QTreeWidget::item:selected, QListWidget::item:selected,
QTableWidget::item:selected { background: #2f6feb; color: #ffffff; }
QHeaderView::section {
    background: #22262f; color: #aeb4bf; border: 0; border-right: 1px solid #2a2e38;
    padding: 6px 8px;
}
QPushButton {
    background: #2f6feb; color: #ffffff; border: 0; border-radius: 6px; padding: 6px 14px;
}
QPushButton:hover { background: #3d7df5; }
QPushButton:pressed { background: #275fd0; }
QPushButton:disabled { background: #333845; color: #7a8190; }
QPushButton[flat="true"] { background: transparent; color: #d7dae0; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QTextEdit {
    background: #1d2026; border: 1px solid #2a2e38; border-radius: 6px; padding: 4px 8px;
}
QComboBox::drop-down { border: 0; }
QToolBar { background: #1d2026; border-bottom: 1px solid #2a2e38; spacing: 6px; }
QStatusBar { background: #1d2026; color: #aeb4bf; }
QScrollBar:vertical { background: #1d2026; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #3a4150; border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #4a5366; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QSplitter::handle { background: #2a2e38; }
QMessageBox { background: #1d2026; }
"""

_LIGHT = """
QWidget { background: #f5f6f8; color: #1f2329; font-size: 13px; }
QTreeWidget, QListWidget, QTableView, QTableWidget {
    background: #ffffff; alternate-background-color: #f2f4f7;
    border: 1px solid #d9dde3; border-radius: 6px; outline: 0;
}
QHeaderView::section { background: #eef0f3; color: #5a6472; border: 0; padding: 6px 8px; }
QPushButton { background: #2f6feb; color: #ffffff; border: 0; border-radius: 6px; padding: 6px 14px; }
QPushButton:hover { background: #3d7df5; }
"""

THEMES = {"dark": _DARK, "light": _LIGHT}


def apply_theme(app: QApplication, name: str = "dark") -> None:
    """套用主题。"""
    app.setStyle("Fusion")
    app.setStyleSheet(THEMES[name])
