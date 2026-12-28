"""校园易物 · 环线。结构色、交互色与语义色。"""
from PyQt6.QtWidgets import QWidget

BG, CARD, TEXT = "#F3F4F1", "#FFFFFF", "#181B1D"
MUTED, LINE = "#535B60", "#D5D9D6"
SIGNAL = "#FFE329"
ACCENT, ACCENT_DARK, ACCENT_SOFT = TEXT, "#060707", "#ECEFEB"
PRICE, SUCCESS, WARN, DANGER = TEXT, "#12613C", "#864006", "#AA2630"
CATEGORY_MARKS = dict(zip(("教材书籍", "数码电子", "生活用品", "运动器材", "服饰鞋包", "乐器文娱", "其他"), "书数生运衣乐物"))
CATEGORY_COLORS = {name: (ACCENT_SOFT, TEXT) for name in CATEGORY_MARKS}

QSS = """
* {font-family:"Microsoft YaHei UI","Microsoft YaHei","Segoe UI",sans-serif;}
QWidget {color:@text; font-size:10.5pt;}
QMainWindow,QDialog {background:@bg;}
#Sidebar,#Header,#LoginForm {background:@card;}
#Sidebar {border-right:1px solid @line;}
#Header {border-bottom:1px solid @line;}
#Card,#Panel {background:@card;border:1px solid @line;border-radius:4px;}
#Card:hover {border-color:@text;}
#AIInsightBox {background:@soft;border:1px solid @line;border-radius:4px;}
#AIInsightLabel {color:@text;font-size:10.5pt;}
#H1 {font-size:20pt;font-weight:800;}
#H2 {font-size:13pt;font-weight:700;}
#Muted {color:@muted;}
#Price,#PriceSmall {font-family:"Bahnschrift","Arial";font-weight:700;font-size:17pt;color:@text;}
#PriceSmall {font-size:15pt;}
#Divider {background:@line;max-height:1px;border:none;}
#Toast,#BubbleMe,#BubbleOther {background:@text;color:white;border-radius:4px;padding:8px 12px;}
#BubbleOther {background:@soft;color:@text;}
#BubbleMe {background:#2C2C2E;color:#F9FAFB;}
QLineEdit,QTextEdit,QPlainTextEdit,QComboBox,QSpinBox,QDoubleSpinBox {
 background:white; border:1px solid #939B9A; border-radius:3px; padding:6px 9px;
 selection-background-color:@text;selection-color:white;placeholder-text-color:@muted;
}
QComboBox {padding-right:25px;}
QComboBox::drop-down {border:none;width:24px;}
QDoubleSpinBox::up-button,QDoubleSpinBox::down-button,QSpinBox::up-button,QSpinBox::down-button {
 width:0;height:0;border:none;}
QComboBox QAbstractItemView {background:white;selection-background-color:@text;selection-color:white;padding:4px;}
QPushButton {background:white;border:1px solid #A1A7A7;border-radius:3px;padding:6px 13px;color:@text;}
QPushButton:hover {background:@soft;border-color:@text;}
QPushButton:pressed {background:@line;}
QPushButton[role="primary"] {background:@signal;border-color:@signal;font-weight:700;color:@text;}
QPushButton[role="primary"]:hover {border-color:@text;background:#FFEF70;}
QPushButton[role="primary"]:pressed {background:#ECCE09;}
QPushButton[role="ghost"] {background:transparent;}
QPushButton[role="ghost"]:hover {background:white;border-color:@text;}
QPushButton[role="ghost"][on="true"] {background:@text;color:white;}
QPushButton[role="nav"] {text-align:left;padding:6px 12px;background:transparent;border:1px solid transparent;color:#373E40;}
QPushButton[role="nav"]:hover {background:@soft;}
QPushButton[role="nav"][active="true"] {background:@text;color:white;border-left:5px solid @signal;font-weight:700;padding-left:8px;}
QPushButton[role="chip"] {padding:6px 12px;background:transparent;border:1px solid transparent;color:#434B4F;}
QPushButton[role="chip"]:hover {background:#E2E5E1;}
QPushButton[role="chip"]:checked {background:@text;color:white;font-weight:700;}
QPushButton[role="link"] {border:1px solid transparent;background:transparent;padding:3px 5px;text-decoration:underline;}
QPushButton[role="link"]:hover {background:@soft;}
QPushButton[role="danger"] {color:@danger;border-color:#BE7777;}
QPushButton[role="heart"] {background:transparent;border:none;padding:0;}
QPushButton[role="heart"]:hover {background:transparent;border:none;}
QPushButton[role="heart"]:checked {background:transparent;border:none;}
QPushButton[role="avatar"] {background:@soft;border:1px solid @line;border-radius:19px;padding:0;font-weight:700;}
QPushButton[role="avatar"]:hover {border-color:@text;}
QPushButton[role="tab"] {border:0;border-bottom:3px solid transparent;background:white;font-size:12pt;padding:5px 2px;color:@muted;}
QPushButton[role="tab"]:checked {border-bottom:3px solid @signal;color:@text;font-weight:700;}
QPushButton:disabled,QPushButton[role]:disabled,QLineEdit:disabled,QComboBox:disabled,QSpinBox:disabled,QTextEdit:disabled {
 background:#E7EAE7;border:1px dashed #929A97;color:#565D60;}
QScrollArea,QScrollArea > QWidget > QWidget {border:none;background:transparent;}
QScrollBar:vertical {background:transparent;width:5px;margin:0;}
QScrollBar:horizontal {background:transparent;height:5px;margin:0;}
QScrollBar::handle {background:@signal;border-radius:2px;min-height:24px;}
QScrollBar::handle:hover {background:#E5C21A;}
QScrollBar::handle:horizontal {min-width:24px;}
QScrollBar::handle:vertical {min-height:24px;}
QScrollBar::add-line,QScrollBar::sub-line {width:0;height:0;}
QScrollBar::add-page,QScrollBar::sub-page {background:transparent;}
QCheckBox {spacing:7px;}
QToolTip {background:@text;color:white;padding:5px 9px;border:none;}
QStatusBar {background:white;border-top:1px solid @line;color:@muted;font-size:10pt;}
QStatusBar::item {border:none;}
QSplitter::handle {background:@line;}
"""
for _key, _color in {"text": TEXT, "bg": BG, "card": CARD, "line": LINE, "muted": MUTED,
                     "signal": SIGNAL, "soft": ACCENT_SOFT, "danger": DANGER}.items():
    QSS = QSS.replace("@" + _key, _color)


def style_sheet(mode: str = "day") -> str:
    """日间浅色 / 夜间低亮护眼主题（保持深色文字可读）。"""
    if str(mode or "day").strip().lower() != "night":
        return QSS
    night = QSS
    for old, new in (
        (BG, "#B2BDB5"),
        (CARD, "#D0D8D1"),
        (LINE, "#93A59A"),
        (MUTED, "#344139"),
        (ACCENT_SOFT, "#C0CCC3"),
    ):
        night = night.replace(old, new)
    night = night.replace("background:white", "background:#E3E9E4")
    return night


def repolish(widget: QWidget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()
