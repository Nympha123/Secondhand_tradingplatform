"""界面配色与全局样式表。"""
from PyQt6.QtWidgets import QWidget

BG = "#F4F5F9"
CARD = "#FFFFFF"
TEXT = "#1F2330"
MUTED = "#7A8194"
LINE = "#E6E8F0"
ACCENT = "#4F46E5"
ACCENT_DARK = "#4338CA"
ACCENT_SOFT = "#EEF0FF"
PRICE = "#F2453D"
SUCCESS = "#12B76A"
WARN = "#F79009"
DANGER = "#D92D20"

CATEGORY_COLORS = {
    "教材书籍": ("#EEF2FF", "#4F46E5"),
    "数码电子": ("#E8F4FF", "#1570EF"),
    "生活用品": ("#EAFBF1", "#12B76A"),
    "运动器材": ("#FFF4E5", "#F79009"),
    "服饰鞋包": ("#FDECF3", "#DB2777"),
    "乐器文娱": ("#F3EDFF", "#7C3AED"),
    "其他": ("#F2F3F7", "#5B6178"),
}

CATEGORY_MARKS = {
    "教材书籍": "书",
    "数码电子": "数",
    "生活用品": "生",
    "运动器材": "运",
    "服饰鞋包": "衣",
    "乐器文娱": "乐",
    "其他": "物",
}

QSS = """
* { font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", sans-serif; }
QWidget { color: #1F2330; font-size: 10pt; }
QMainWindow, QDialog { background: #F4F5F9; }

#Sidebar { background: #FFFFFF; border-right: 1px solid #E6E8F0; }
#Header  { background: #FFFFFF; border-bottom: 1px solid #E6E8F0; }
#Card    { background: #FFFFFF; border: 1px solid #E6E8F0; border-radius: 12px; }
#Card:hover { border: 1px solid #B9BCF0; }
#Panel   { background: #FFFFFF; border: 1px solid #E6E8F0; border-radius: 12px; }
#LogoBadge {
    background: #4F46E5; color: #FFFFFF; border-radius: 10px;
    font-size: 15pt; font-weight: 700;
}
#H1 { font-size: 19pt; font-weight: 700; }
#H2 { font-size: 13pt; font-weight: 600; }
#Muted { color: #7A8194; }
#Price { color: #F2453D; font-weight: 700; font-size: 15pt; }
#PriceSmall { color: #F2453D; font-weight: 700; font-size: 12pt; }
#Divider { background: #EDEFF5; max-height: 1px; border: none; }
#Toast { background: #1F2330; color: #FFFFFF; border-radius: 8px; padding: 8px 14px; }
#BubbleMe { background: #4F46E5; color: #FFFFFF; border-radius: 10px; padding: 8px 12px; }
#BubbleOther { background: #F2F3F7; color: #1F2330; border-radius: 10px; padding: 8px 12px; }
#BrandPanel { background: #4F46E5; border-radius: 0px; }

QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background: #FFFFFF; border: 1px solid #E1E4EE; border-radius: 8px;
    padding: 7px 10px; selection-background-color: #4F46E5; selection-color: #FFFFFF;
}
QComboBox { padding-right: 26px; }
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus,
QSpinBox:focus, QDoubleSpinBox:focus { border: 1px solid #4F46E5; }
QLineEdit:disabled, QTextEdit:disabled { background: #F7F8FC; color: #9AA0B4; }
QComboBox::drop-down { border: none; width: 24px; }
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button,
QSpinBox::up-button, QSpinBox::down-button { width: 0px; height: 0px; border: none; }
QComboBox QAbstractItemView {
    border: 1px solid #E1E4EE; background: #FFFFFF; outline: none;
    selection-background-color: #EEF0FF; selection-color: #4F46E5; padding: 4px;
}

QPushButton {
    background: #FFFFFF; border: 1px solid #E1E4EE; border-radius: 8px;
    padding: 7px 14px; color: #333849;
}
QPushButton:hover { border-color: #C7CBE0; background: #FAFAFF; }
QPushButton:pressed { background: #F0F1FA; }
QPushButton:disabled { color: #A5AABB; background: #F7F8FC; border-color: #EAECF3; }
QPushButton[role="primary"] {
    background: #4F46E5; color: #FFFFFF; border: none; font-weight: 600;
}
QPushButton[role="primary"]:hover { background: #4338CA; }
QPushButton[role="primary"]:pressed { background: #3730A3; }
QPushButton[role="primary"]:disabled { background: #B9BCF0; color: #FFFFFF; }
QPushButton[role="ghost"] { background: transparent; border: 1px solid #D9DCEA; }
QPushButton[role="ghost"][on="true"] { color: #F2453D; border-color: #F5C2BE; }
QPushButton[role="nav"] {
    text-align: left; padding: 10px 14px; border: none; background: transparent;
    border-radius: 8px; color: #4A5064;
}
QPushButton[role="nav"]:hover { background: #F2F3FA; }
QPushButton[role="nav"][active="true"] {
    background: #EEF0FF; color: #4F46E5; font-weight: 600;
}
QPushButton[role="chip"] {
    border-radius: 15px; padding: 5px 15px; background: #FFFFFF;
    border: 1px solid #E1E4EE; color: #5B6178;
}
QPushButton[role="chip"]:hover { border-color: #B9BCF0; color: #4F46E5; }
QPushButton[role="chip"]:checked {
    background: #4F46E5; border-color: #4F46E5; color: #FFFFFF;
}
QPushButton[role="link"] {
    border: none; background: transparent; color: #4F46E5; padding: 2px 4px;
}
QPushButton[role="link"]:hover { color: #3730A3; text-decoration: underline; }
QPushButton[role="danger"] { color: #D92D20; border-color: #F5C2BE; }
QPushButton[role="heart"] {
    border: none; background: transparent; border-radius: 14px;
    color: #B0B5C6; font-size: 13pt; padding: 0px;
}
QPushButton[role="heart"]:hover { color: #F2453D; }
QPushButton[role="heart"]:checked { color: #F2453D; }

QScrollArea, QScrollArea > QWidget > QWidget { border: none; background: transparent; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 0px; }
QScrollBar::handle:vertical { background: #D3D7E4; border-radius: 4px; min-height: 32px; }
QScrollBar::handle:vertical:hover { background: #B9BECF; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal { background: transparent; height: 8px; }
QScrollBar::handle:horizontal { background: #D3D7E4; border-radius: 4px; min-width: 32px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0px; }

QCheckBox { spacing: 6px; color: #4A5064; }
QCheckBox::indicator { width: 15px; height: 15px; border-radius: 4px; border: 1px solid #C7CBE0; background: #FFFFFF; }
QCheckBox::indicator:checked { background: #4F46E5; border-color: #4F46E5; }

QToolTip { background: #1F2330; color: #FFFFFF; border: none; padding: 5px 9px; border-radius: 6px; }

QStatusBar { background: #FFFFFF; border-top: 1px solid #E6E8F0; color: #7A8194; }
QStatusBar::item { border: none; }

QSplitter::handle { background: #EDEFF5; }
"""


def repolish(widget: QWidget):
    """动态属性改变后刷新样式。"""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()
