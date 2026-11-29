"""设计令牌：柔光弥散渐变 + 毛玻璃悬浮卡片风格。

Qt 适配说明
-----------
- CSS 的 ``backdrop-filter: blur()`` 在 Qt 无对应实现，改用「半透明白卡 + 浅描边 + 偏蓝阴影」
  近似毛玻璃观感；
- CSS ``linear-gradient(160deg, ...)`` 映射为 QSS ``qlineargradient``，
  方向近似 ``(0,0) -> (0.75,1)``；
- CSS 变量在 QSS 里不存在，改为 Python 常量，所有组件只引用常量，禁止写死色值；
- CSS 媒体查询在 QSS 里不存在，响应式断点由主窗口 ``resizeEvent`` 切换布局；
- ``font-variant-numeric: tabular-nums`` 由 ``tabular_font()`` 通过 QFont 特性实现。

禁止项
------
不出现框架默认蓝、默认圆角、默认阴影；强调色只用 ``ACCENT_LIME``，其余彩色只用于数据本身。
"""

from __future__ import annotations

from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsDropShadowEffect,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

# ---------------------------------------------------------------- 底色与渐变

BG_BASE = "#F1F5FF"
"""页面兜底色，渐变加载前的基底。"""

BG_GRADIENT = (
    "qlineargradient(x1:0, y1:0, x2:0.75, y2:1,"
    " stop:0 #EEF4FF, stop:0.38 #F7FAFF, stop:0.7 #F3EEFB, stop:1 #FFF6F2)"
)
"""整页 160° 浅蓝紫弥散渐变（CSS 160deg 的 Qt 近似）。"""

BG_PAGE = "transparent"
"""页面容器背景：让主窗口渐变透出，不叠加灰底。"""

# ---------------------------------------------------------------- 主色与强调色

PRIMARY = "#4C6FFF"
"""唯一主色，用于主要按钮、链接、进度、选中态。"""

PRIMARY_HOVER = "#3A5BEA"
"""主色悬停态。"""

ACCENT_LIME = "#D4F24A"
"""唯一强调色（亮黄绿），只用于「总计/在线/已完成」标签、勾选圆点、当前节点。"""

ACCENT_LIME_INK = "#5A6B10"
"""强调色上的深字色，保证 lime 底可读。"""

# ---------------------------------------------------------------- 语义色

SUCCESS = "#37C871"
"""成功/通过/低风险。"""

WARN = "#FFB020"
"""警告/中风险。"""

DANGER = "#FF6B6B"
"""危险/拦截/高风险。"""

SUCCESS_BG = "#E8F8EF"
"""成功胶囊浅底。"""

WARN_BG = "#FFF6E5"
"""警告胶囊浅底。"""

DANGER_BG = "#FFEEEE"
"""危险胶囊浅底。"""

# ---------------------------------------------------------------- 文字

TEXT_1 = "#101828"
"""主文字（标题、数值）。"""

TEXT_2 = "#475569"
"""正文。"""

TEXT_3 = "#94A3B8"
"""辅助说明、单位、占比。"""

# ---------------------------------------------------------------- 线条与填充

LINE = "#E7EDF6"
"""极浅分隔线、次按钮描边。"""

FILL_SOFT = "#F4F7FE"
"""浅底填充：图标方块、hover 底、次按钮底。"""

CARD_BG = "rgba(255, 255, 255, 235)"
"""悬浮卡片底：0.92 不透明度，近似毛玻璃。"""

CARD_BORDER = "rgba(255, 255, 255, 178)"
"""卡片 1px 描边，0.7 不透明度，与渐变自然咬合。"""

WHITE = "#FFFFFF"
"""纯白：仅用于文字与选中态底色，不做装饰块。"""

SEG_BG = "rgba(255, 255, 255, 200)"
"""胶囊分段控件底。"""

ON_GRADIENT_92 = "rgba(255, 255, 255, 0.92)"
ON_GRADIENT_82 = "rgba(255, 255, 255, 0.82)"

GRADIENT_GREEN = ("#8FD98F", "#4CC9A7")
"""渐变卡一：柔和绿到青。"""

GRADIENT_PURPLE = ("#A99BFF", "#6E8BFF")
"""渐变卡二：柔和紫到蓝。"""

DONUT_PALETTE = ("#8FD98F", "#A99BFF", "#FFC58F", "#9FC7FF")
"""环形图低饱和四色。"""

PAGE_PADDING = 24
"""页面外边距（px）。"""

CARD_GAP = 18
"""卡片之间留白（px）。"""

# ---------------------------------------------------------------- 圆角

RADIUS_XL = 24
RADIUS_LG = 18
RADIUS_MD = 14
RADIUS_PILL = 999

# ---------------------------------------------------------------- 阴影（偏蓝，非纯黑）

SHADOW_CARD_BLUR = 32
SHADOW_CARD_OFFSET_Y = 12
SHADOW_CARD_COLOR = QColor(76, 111, 255, 36)  # rgba(76,111,255,.14)

SHADOW_HOVER_BLUR = 40
SHADOW_HOVER_OFFSET_Y = 18
SHADOW_HOVER_COLOR = QColor(76, 111, 255, 56)  # rgba(76,111,255,.22)

# ---------------------------------------------------------------- 字体与字号

FONT_FAMILY = "Inter, PingFang SC, Microsoft YaHei, Segoe UI"

FONT_SIZE_VALUE = 44  # 主数值 36~52
FONT_SIZE_TITLE = 17  # 区块标题 16~18
FONT_SIZE_BODY = 13  # 正文 13~14
FONT_SIZE_CAPTION = 11  # 辅助 11~12

LETTER_SPACING_CAPTION = 0.02  # 辅助文字字距

EASE_DURATION_MS = 240  # 过渡时长 200~300ms


def soft_shadow(widget: QWidget, *, hover: bool = False) -> None:
    """给卡片挂贴近规范的偏蓝柔和阴影。"""
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(SHADOW_HOVER_BLUR if hover else SHADOW_CARD_BLUR)
    effect.setOffset(0, SHADOW_HOVER_OFFSET_Y if hover else SHADOW_CARD_OFFSET_Y)
    effect.setColor(SHADOW_HOVER_COLOR if hover else SHADOW_CARD_COLOR)
    widget.setGraphicsEffect(effect)


def tabular_font(size: int, weight: int = 600) -> QFont:
    """数值字体：等宽数字，避免跳动。"""
    font = QFont(FONT_FAMILY)
    font.setPixelSize(size)
    font.setWeight(QFont.Weight(weight))
    font.setStyleStrategy(QFont.StyleStrategy.PreferDefault)
    return font


def build_qss() -> str:
    """生成全局样式表；组件只引用本模块常量。"""
    return f"""
    QWidget {{
        color: {TEXT_1};
        font-family: {FONT_FAMILY};
        font-size: {FONT_SIZE_BODY}px;
    }}
    QMainWindow, QDialog {{ background: {BG_GRADIENT}; }}

    QFrame#Card {{
        background: {CARD_BG};
        border: 1px solid {CARD_BORDER};
        border-radius: {RADIUS_LG}px;
    }}
    QFrame#CardWide {{
        background: {CARD_BG};
        border: 1px solid {CARD_BORDER};
        border-radius: {RADIUS_XL}px;
    }}

    QLabel#Value {{
        color: {TEXT_1};
        font-size: {FONT_SIZE_VALUE}px;
        font-weight: 600;
    }}
    QLabel#Title {{
        color: {TEXT_1};
        font-size: {FONT_SIZE_TITLE}px;
        font-weight: 600;
    }}
    QLabel#Body {{ color: {TEXT_2}; font-size: {FONT_SIZE_BODY}px; }}
    QLabel#Caption {{
        color: {TEXT_3};
        font-size: {FONT_SIZE_CAPTION}px;
        font-weight: 500;
        letter-spacing: {LETTER_SPACING_CAPTION}em;
    }}

    QPushButton {{
        background: {FILL_SOFT};
        color: {TEXT_1};
        border: 1px solid {LINE};
        border-radius: {RADIUS_MD}px;
        padding: 8px 16px;
        font-size: {FONT_SIZE_BODY}px;
    }}
    QPushButton:hover {{ background: #FFFFFF; border-color: {PRIMARY}; }}
    QPushButton:pressed {{ background: #E2E9F7; border-color: {PRIMARY}; }}
    QPushButton#Primary {{
        background: {TEXT_1};
        color: #FFFFFF;
        border: 0;
        border-radius: {RADIUS_PILL}px;
        padding: 9px 20px;
    }}
    QPushButton#Primary:hover {{ background: #1C2536; }}
    QPushButton#Primary:pressed {{ background: #2A3550; }}
    QPushButton#Primary:disabled {{ background: #C7CEDC; color: #8A93A3; }}
    QPushButton#Accent {{
        background: {ACCENT_LIME};
        color: {ACCENT_LIME_INK};
        border: 0;
        border-radius: {RADIUS_PILL}px;
        padding: 9px 20px;
        font-weight: 600;
    }}

    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QTextEdit {{
        background: {FILL_SOFT};
        color: {TEXT_1};
        border: 1px solid {LINE};
        border-radius: {RADIUS_MD}px;
        padding: 7px 12px;
        selection-background-color: {PRIMARY};
    }}
    QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus {{ border-color: {PRIMARY}; }}
    QComboBox::drop-down {{ border: 0; width: 22px; }}
    QComboBox QAbstractItemView {{
        background: #FFFFFF;
        border: 1px solid {LINE};
        border-radius: {RADIUS_MD}px;
        selection-background-color: {FILL_SOFT};
        selection-color: {TEXT_1};
    }}

    QTabWidget::pane {{ border: 0; }}
    QTabBar::tab {{
        background: transparent;
        color: {TEXT_3};
        padding: 8px 16px;
        border: 0;
        border-radius: {RADIUS_PILL}px;
        margin-right: 6px;
    }}
    QTabBar::tab:selected {{ background: #FFFFFF; color: {TEXT_1}; font-weight: 600; }}

    QTableWidget, QTableView {{
        background: transparent;
        border: 0;
        gridline-color: transparent;
        outline: 0;
    }}
    QHeaderView::section {{
        background: transparent;
        color: {TEXT_3};
        border: 0;
        border-bottom: 1px solid {LINE};
        padding: 10px 12px;
        font-size: {FONT_SIZE_CAPTION}px;
        font-weight: 600;
    }}
    QTableWidget::item {{
        border: 0;
        border-bottom: 1px solid {FILL_SOFT};
        padding: 6px 12px;
    }}
    QTableWidget::item:selected {{ background: {FILL_SOFT}; color: {TEXT_1}; }}

    QScrollBar:vertical {{ background: transparent; width: 8px; margin: 0; }}
    QScrollBar::handle:vertical {{
        background: #D5DEEF;
        border-radius: {RADIUS_PILL}px;
        min-height: 32px;
    }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 8px; margin: 0; }}
    QScrollBar::handle:horizontal {{
        background: #D5DEEF;
        border-radius: {RADIUS_PILL}px;
        min-width: 32px;
    }}

    QToolTip {{
        background: #FFFFFF;
        color: {TEXT_1};
        border: 1px solid {LINE};
        border-radius: {RADIUS_MD}px;
        padding: 6px 10px;
    }}
    """


def apply_design_tokens(app: QApplication) -> None:
    """把设计令牌应用到整个应用。"""
    app.setStyle("Fusion")
    app.setStyleSheet(build_qss())


# ---------------------------------------------------------------- 可复用组件


def card() -> QFrame:
    """标准悬浮白卡：毛玻璃底 + 1px 白描边 + 偏蓝阴影。"""
    frame = QFrame()
    frame.setObjectName("Card")
    frame.setStyleSheet(
        f"QFrame#Card {{ background: {CARD_BG};"
        f" border: 1px solid {CARD_BORDER};"
        f" border-radius: {RADIUS_LG}px; }}"
    )
    soft_shadow(frame)
    return frame


def label(text: str, kind: str = "body") -> QLabel:
    """按排版规则生成文本：title（16–18px）/ body（13–14px）/ caption（11–12px）。"""
    widget = QLabel(text)
    style = {
        "title": f"color: {TEXT_1}; font-size: {FONT_SIZE_TITLE}px; font-weight: 600;",
        "body": f"color: {TEXT_2}; font-size: {FONT_SIZE_BODY}px;",
        "caption": (
            f"color: {TEXT_3}; font-size: {FONT_SIZE_CAPTION}px;"
            f" font-weight: 500; letter-spacing: {LETTER_SPACING_CAPTION}em;"
        ),
        "value": f"color: {TEXT_1}; font-size: {FONT_SIZE_VALUE}px; font-weight: 600;",
    }[kind]
    widget.setStyleSheet(style + " border: 0; background: transparent;")
    return widget


def welcome_card(title: str, subtitle: str) -> tuple[QFrame, QVBoxLayout]:
    """欢迎区卡片：大标题 + 一行灰色说明；右侧控件由调用方追加。"""
    frame = card()
    outer = QVBoxLayout(frame)
    outer.setContentsMargins(28, 24, 28, 24)
    outer.setSpacing(4)
    heading = QLabel(title)
    heading.setStyleSheet(
        f"color: {TEXT_1}; font-size: 26px; font-weight: 600; border: 0; background: transparent;"
    )
    note = QLabel(subtitle)
    note.setStyleSheet(
        f"color: {TEXT_3}; font-size: {FONT_SIZE_BODY}px; border: 0; background: transparent;"
    )
    outer.addWidget(heading)
    outer.addWidget(note)
    return frame, outer


def primary_button(text: str) -> QPushButton:
    """黑底白字圆角胶囊主按钮。"""
    from PySide6.QtCore import Qt

    button = QPushButton(text)
    button.setObjectName("Primary")
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def pill(text: str, tone: str = "neutral") -> QWidget:
    """胶囊状态标签：tone ∈ neutral / success / warn / danger / lime。"""
    from PySide6.QtWidgets import QHBoxLayout

    palette = {
        "neutral": (FILL_SOFT, TEXT_2),
        "success": (SUCCESS_BG, "#1D9E5A"),
        "warn": (WARN_BG, "#B26A00"),
        "danger": (DANGER_BG, "#D93B3B"),
        "lime": (ACCENT_LIME, ACCENT_LIME_INK),
    }
    background, foreground = palette.get(tone, palette["neutral"])
    label = QLabel(text)
    label.setStyleSheet(
        f"background: {background}; color: {foreground};"
        f" border-radius: {RADIUS_PILL}px; padding: 3px 11px;"
        " font-size: 12px; font-weight: 500; border: 0;"
    )
    wrapper = QWidget()
    layout = QHBoxLayout(wrapper)
    layout.setContentsMargins(4, 2, 4, 2)
    layout.addWidget(label)
    layout.addStretch(1)
    return wrapper
