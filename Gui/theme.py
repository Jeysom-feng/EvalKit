"""界面主题：深色为主、浅色可切换，圆角柔和风格。"""

from __future__ import annotations

from PySide6.QtWidgets import QApplication

_DARK = """
* { font-family: "Microsoft YaHei", "Segoe UI", sans-serif; }
QWidget { background: #14161b; color: #dfe3ea; font-size: 13px; }
QMainWindow, QDialog { background: #14161b; }

QTreeWidget, QListWidget, QTableView, QTableWidget {
    background: #1c1f26; alternate-background-color: #20242c;
    border: 1px solid #2b303b; border-radius: 10px; outline: 0;
    padding: 2px;
}
QTreeWidget::item, QListWidget::item { padding: 7px 10px; border-radius: 6px; }
QTreeWidget::item:hover, QListWidget::item:hover { background: #262b35; }
QTreeWidget::item:selected, QListWidget::item:selected,
QTableWidget::item:selected { background: #2f5fae; color: #ffffff; border-radius: 4px; }
QTableWidget::item { padding: 4px 6px; }

QHeaderView::section {
    background: #232833; color: #9aa3b2; border: 0;
    border-right: 1px solid #2b303b; padding: 8px 10px; font-weight: 600;
}

QPushButton {
    background: #3f7ce0; color: #ffffff; border: 0; border-radius: 8px;
    padding: 8px 16px; font-weight: 600;
}
QPushButton:hover { background: #4d8bf0; }
QPushButton:pressed { background: #356bc4; }
QPushButton:disabled { background: #2a2f3a; color: #6c7482; }
QPushButton[flat="true"] { background: transparent; color: #c6cdd8; font-weight: 500; }
QPushButton[flat="true"]:hover { background: #262b35; color: #ffffff; }

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QTextEdit {
    background: #1c1f26; border: 1px solid #2b303b; border-radius: 8px;
    padding: 6px 10px; selection-background-color: #3f7ce0;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus {
    border: 1px solid #3f7ce0;
}
QComboBox::drop-down { border: 0; width: 24px; }
QComboBox QAbstractItemView {
    background: #1c1f26; border: 1px solid #2b303b; border-radius: 8px;
    selection-background-color: #2f5fae;
}

QGroupBox {
    border: 1px solid #2b303b; border-radius: 10px; margin-top: 12px;
    padding-top: 8px; font-weight: 600;
}
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; color: #9aa3b2; }

QTabWidget::pane { border: 1px solid #2b303b; border-radius: 10px; top: -1px; }
QTabBar::tab {
    background: transparent; color: #9aa3b2; padding: 8px 18px;
    border: 0; border-bottom: 2px solid transparent; margin-right: 4px;
}
QTabBar::tab:selected { color: #ffffff; border-bottom: 2px solid #3f7ce0; }
QTabBar::tab:hover { color: #dfe3ea; }

QProgressBar {
    background: #1c1f26; border: 0; border-radius: 8px; height: 10px; text-align: center;
}
QProgressBar::chunk { background: #3f7ce0; border-radius: 8px; }

QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #343b48; border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #465062; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: #343b48; border-radius: 5px; min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; }

QSplitter::handle { background: #2b303b; }
QToolTip { background: #232833; color: #dfe3ea; border: 1px solid #2b303b; border-radius: 6px; }
QStatusBar { background: #191c22; color: #8a93a3; }
QMessageBox { background: #1c1f26; }
"""

_LIGHT = """
* { font-family: "Microsoft YaHei", "Segoe UI", sans-serif; }
QWidget { background: #f4f6f9; color: #1f2329; font-size: 13px; }
QMainWindow, QDialog { background: #f4f6f9; }

QTreeWidget, QListWidget, QTableView, QTableWidget {
    background: #ffffff; alternate-background-color: #f2f5f9;
    border: 1px solid #dfe3ea; border-radius: 10px; outline: 0; padding: 2px;
}
QTreeWidget::item, QListWidget::item { padding: 7px 10px; border-radius: 6px; }
QTreeWidget::item:hover, QListWidget::item:hover { background: #eef1f6; }
QTreeWidget::item:selected, QListWidget::item:selected,
QTableWidget::item:selected { background: #dbe7fb; color: #1f2329; border-radius: 4px; }

QHeaderView::section {
    background: #f0f3f8; color: #5a6472; border: 0;
    border-right: 1px solid #dfe3ea; padding: 8px 10px; font-weight: 600;
}

QPushButton {
    background: #3f7ce0; color: #ffffff; border: 0; border-radius: 8px;
    padding: 8px 16px; font-weight: 600;
}
QPushButton:hover { background: #4d8bf0; }
QPushButton:pressed { background: #356bc4; }
QPushButton:disabled { background: #dfe3ea; color: #9aa3b2; }
QPushButton[flat="true"] { background: transparent; color: #3f7ce0; font-weight: 500; }
QPushButton[flat="true"]:hover { background: #eef1f6; }

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QTextEdit {
    background: #ffffff; border: 1px solid #dfe3ea; border-radius: 8px;
    padding: 6px 10px; selection-background-color: #3f7ce0;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus {
    border: 1px solid #3f7ce0;
}

QGroupBox {
    border: 1px solid #dfe3ea; border-radius: 10px; margin-top: 12px;
    padding-top: 8px; font-weight: 600;
}
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; color: #5a6472; }

QTabWidget::pane { border: 1px solid #dfe3ea; border-radius: 10px; }
QTabBar::tab {
    background: transparent; color: #5a6472; padding: 8px 18px;
    border: 0; border-bottom: 2px solid transparent; margin-right: 4px;
}
QTabBar::tab:selected { color: #1f2329; border-bottom: 2px solid #3f7ce0; }

QProgressBar {
    background: #eef1f6; border: 0; border-radius: 8px; height: 10px; text-align: center;
}
QProgressBar::chunk { background: #3f7ce0; border-radius: 8px; }

QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #ccd2db; border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #b3bbc7; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }

QSplitter::handle { background: #dfe3ea; }
QStatusBar { background: #ffffff; color: #5a6472; }
"""

THEMES = {"dark": _DARK, "light": _LIGHT}


def apply_theme(app: QApplication, name: str = "dark") -> None:
    """套用主题。"""
    app.setStyle("Fusion")
    app.setStyleSheet(THEMES[name])
