"""可复用的界面组件：商品卡片、网格、空状态、聊天气泡、轻提示。"""
import base64
import html

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (QComboBox, QFrame, QGraphicsOpacityEffect, QGridLayout,
                             QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout,
                             QWidget)

from client.ui.visual import symbol, button_icon
from client.ui.theme import CATEGORY_COLORS, CATEGORY_MARKS, MUTED, repolish

CARD_W = 248
CARD_H = 248
CARD_COVER_H = 132  # 去掉底部署名行后，把图片竖向拉伸以填满卡片
MIN_CARD_W = 220  # 自适应列宽的下限；全屏时多排一列填补右侧空白
GAP = 16


def decode_pixmap(b64: str):
    """把服务端返回的 base64 图片解成 QPixmap；失败返回 None。"""
    if not b64:
        return None
    try:
        raw = base64.b64decode(b64)
    except Exception:
        return None
    pix = QPixmap()
    if not pix.loadFromData(raw):
        return None
    return pix


def crop_cover(pix: QPixmap, w: int, h: int) -> QPixmap:
    """等比缩放后居中裁剪到 w×h，用做卡片/详情封面。"""
    scaled = pix.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                        Qt.TransformationMode.SmoothTransformation)
    x = max(0, (scaled.width() - w) // 2)
    y = max(0, (scaled.height() - h) // 2)
    return scaled.copy(x, y, w, h)


def status_chip(text: str) -> tuple:
    """状态徽章文案对应的 (背景, 前景色)。"""
    if text == "已预订":
        return "#FFF4E5", "#864006"
    if text == "已售出":
        return "#E9EDE9", "#535B60"
    return "#EAFBF1", "#12613C"


class Combo(QComboBox):
    """自绘下拉箭头：QSS 去掉原生箭头后不会留下空白按钮。"""

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#535B60"), 1.4))
        cx = self.width() - 15
        cy = self.height() // 2 - 1
        painter.drawLine(cx - 4, cy - 2, cx, cy + 2)
        painter.drawLine(cx + 4, cy - 2, cx, cy + 2)


def hdivider() -> QFrame:
    line = QFrame()
    line.setObjectName("Divider")
    line.setFixedHeight(1)
    line.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    return line


def fmt_price(value) -> str:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return "¥ 0"
    return f"¥ {num:g}"


def short_time(text: str) -> str:
    """'2026-11-02 12:30:00' -> '11-02 12:30'"""
    if not text:
        return ""
    try:
        date, clock = text.split(" ")
        return f"{date[5:]} {clock[:5]}"
    except ValueError:
        return text


class CategoryMark(QLabel):
    """分类色块 + 单字标识，避免依赖 emoji 字体。"""

    def __init__(self, category: str, size: int = 64, parent=None):
        super().__init__(parent)
        bg, fg = CATEGORY_COLORS.get(category, CATEGORY_COLORS["其他"])
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setPixmap(symbol(category, int(size * .46), MUTED))
        self.setStyleSheet(
            f"background:{bg}; color:{fg}; border-radius:{size // 4}px;"
            f"font-size:{int(size * 0.4)}px; font-weight:700;")


class ProductCard(QFrame):
    clicked = pyqtSignal(int)
    favorite_clicked = pyqtSignal(int, bool)

    def __init__(self, product: dict, parent=None, width: int = CARD_W):
        super().__init__(parent)
        self.product = product
        self.card_width = max(MIN_CARD_W, int(width))
        self.setObjectName("Card")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(f"{product.get('title','')}，{fmt_price(product.get('price'))}，回车查看详情")
        self.setFixedSize(self.card_width, CARD_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        cover = QFrame()
        bg, _ = CATEGORY_COLORS.get(product.get("category", "其他"), CATEGORY_COLORS["其他"])
        cover.setObjectName("Cover")
        cover.setFixedHeight(CARD_COVER_H)
        cover.setStyleSheet(f"#Cover {{ background:{bg}; border-radius:2px; }}")
        cover_layout = QVBoxLayout(cover)
        cover_layout.setContentsMargins(0, 0, 0, 0)
        thumb = decode_pixmap(product.get("thumb") or "")
        if thumb is not None:
            img_label = QLabel()
            img_label.setFixedSize(self.card_width - 24, CARD_COVER_H)
            img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            img_label.setPixmap(crop_cover(thumb, self.card_width - 24, CARD_COVER_H))
            img_label.setStyleSheet("background:transparent;")
            cover_layout.addWidget(img_label)
        else:
            category = product.get("category") or "其他"
            mark = QLabel()
            mark.setPixmap(symbol(category, 32, "#414C50"))
            mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
            caption = QLabel(category)
            caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
            caption.setStyleSheet(f"font-size:10pt;color:{MUTED};")
            cover_layout.setSpacing(4)
            cover_layout.addStretch()
            cover_layout.addWidget(mark)
            cover_layout.addWidget(caption)
            cover_layout.addStretch()

        self.heart = QPushButton()
        self.heart.setProperty("role", "heart")
        self.heart.setCheckable(True)
        button_icon(self.heart, "我的收藏", 18)
        self.heart.setAccessibleName("收藏或取消收藏 " + product.get("title",""))
        self.heart.setFixedSize(32, 32)
        self.heart.setCursor(Qt.CursorShape.PointingHandCursor)
        self.heart.setChecked(bool(product.get("favorited")))
        self.heart.toggled.connect(lambda on: self.heart.setToolTip("已收藏，点击取消" if on else "收藏"))
        self.heart.setToolTip("已收藏，点击取消" if self.heart.isChecked() else "收藏")
        self.heart.clicked.connect(self._on_heart)
        root.addWidget(cover)
        root.addWidget(hdivider())

        title_text = product.get("title", "")
        # 参考「包邮」高亮标签：在商品名前用彩色底标签标识状态（在售绿 / 售空红 / 已预订橙）
        status_tags = {"on_sale": ("在售", "#1E8E5A"),
                       "reserved": ("已预订", "#D98A1F"),
                       "sold": ("售空", "#D94848")}
        tag_label, tag_bg = status_tags.get(str(product.get("status") or "on_sale"), ("", ""))
        safe_title = html.escape(title_text)
        if tag_label:
            safe_title = (f'<span style="background-color:{tag_bg};color:#FFFFFF;font-size:8.5pt;">'
                          f'&nbsp;{tag_label}&nbsp;</span>&nbsp;' + safe_title)
        title = QLabel(safe_title)
        title.setTextFormat(Qt.TextFormat.RichText)
        title.setToolTip(title_text)
        title.setWordWrap(True)
        title.setFixedHeight(42)
        title.setStyleSheet("font-weight:600; font-size:10.5pt; background:transparent;")
        # 收藏心形放到商品名同一行的右侧，不再盖在图片右上角
        title_row = QHBoxLayout()
        title_row.setSpacing(6)
        title_row.addWidget(title, 1)
        title_row.addWidget(self.heart, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(title_row)

        price_row = QHBoxLayout()
        price_row.setSpacing(6)
        price = QLabel(fmt_price(product.get("price")))
        price.setObjectName("PriceSmall")
        price_row.addWidget(price)
        price_row.addStretch(1)
        stats = QLabel(f"{product.get('views', 0)} 浏览 · {product.get('message_count', 0)} 留言")
        stats.setStyleSheet(f"color:{MUTED}; font-size:10pt; background:transparent;")
        price_row.addWidget(stats)
        root.addLayout(price_row)

    def _on_heart(self):
        self.favorite_clicked.emit(int(self.product.get("id", 0)), self.heart.isChecked())

    def set_favorited(self, value: bool):
        self.heart.blockSignals(True)
        self.heart.setChecked(value)
        self.heart.setToolTip("已收藏，点击取消" if value else "收藏")
        self.heart.blockSignals(False)
        repolish(self.heart)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit(int(self.product["id"]))
        else:
            super().keyPressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(int(self.product.get("id", 0)))
        super().mouseReleaseEvent(event)


class ProductGrid(QWidget):
    """自适应列数的商品网格：宽度变化时自动重排。"""

    product_clicked = pyqtSignal(int)
    favorite_clicked = pyqtSignal(int, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._products = []
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self._grid = QGridLayout(self)
        self._grid.setSizeConstraint(QGridLayout.SizeConstraint.SetNoConstraint)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(GAP)
        self._grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._cols = 0
        self._card_w = CARD_W
        self._empty = None

    def set_products(self, products):
        self._products = list(products)
        self._cols = 0
        self._rebuild()

    def _metrics_for(self, width: int):
        """按可用宽度选择最接近原卡片宽度的列数，再均匀摊开卡片宽度填满整行。"""
        width = max(int(width), CARD_W)
        cols = max(1, round((width + GAP) / (CARD_W + GAP)))
        while cols > 1 and (width - (cols - 1) * GAP) // cols < MIN_CARD_W:
            cols -= 1
        card_w = max(MIN_CARD_W, (width - (cols - 1) * GAP) // cols)
        return cols, card_w

    def _columns_for(self, width: int) -> int:
        return self._metrics_for(width)[0]

    def _rebuild(self):
        while self._grid.count():
            item = self._grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        if not self._products:
            self._cols = 0
            self.setMinimumHeight(0)
            return
        cols, card_w = self._metrics_for(max(self.width(), CARD_W))
        self._cols = cols
        self._card_w = card_w
        rows = (len(self._products) + cols - 1) // cols
        self.setMinimumHeight(rows * (CARD_H + GAP) - GAP)
        for index, product in enumerate(self._products):
            card = ProductCard(product, self, card_w)
            card.clicked.connect(self.product_clicked)
            card.favorite_clicked.connect(self.favorite_clicked)
            self._grid.addWidget(card, index // cols, index % cols,
                                 Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self._products:
            return
        cols, card_w = self._metrics_for(self.width())
        if cols != self._cols or card_w != self._card_w:
            self._rebuild()


class EmptyState(QWidget):
    def __init__(self, title="这里还什么都没有", hint="换个分类或关键词试试", parent=None,
                 *, art_factory=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 24, 0, 24)
        layout.setSpacing(8)
        layout.addStretch(1)
        if art_factory is not None:
            layout.addWidget(art_factory())
            layout.addSpacing(8)
        text = QLabel(title)
        text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        text.setStyleSheet(f"color:{MUTED}; font-size:12pt; font-weight:600;")
        layout.addWidget(text)
        # 带点线轨道动画的空状态只保留标题，不再显示下方的说明性文字
        if hint and art_factory is None:
            sub = QLabel(hint)
            sub.setWordWrap(True)
            sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
            sub.setStyleSheet("color:#535B60; font-size:10pt;")
            layout.addWidget(sub)
        layout.addStretch(1)


class ChatBubble(QWidget):
    def __init__(self, text: str, mine: bool, name: str = "", meta: str = "", parent=None,
                 max_width: int = 400):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 2, 0, 2)
        row.setSpacing(8)

        bubble = QFrame()
        bubble.setObjectName("BubbleMe" if mine else "BubbleOther")
        box = QVBoxLayout(bubble)
        box.setContentsMargins(12, 8, 12, 8)
        box.setSpacing(3)
        if name and not mine:
            who = QLabel(name)
            who.setStyleSheet("color:#535B60; font-size:10pt; background:transparent;")
            box.addWidget(who)
        body = QLabel(text)
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body.setStyleSheet("background:transparent; color:white;" if mine else "background:transparent; color:#181B1D;")
        # 按实际字体宽度定气泡宽（上限 max_width），避免中文短句在末尾只剩一两个字换行
        body.ensurePolished()
        text_width = body.fontMetrics().horizontalAdvance(text.replace("\n", " "))
        bubble.setFixedWidth(min(max_width, max(130, text_width + 60)))
        box.addWidget(body)
        if meta:
            tail = QLabel(meta)
            tail.setStyleSheet(
                f"color:{'rgba(255,255,255,0.75)' if mine else '#535B60'}; font-size:10pt;"
                "background:transparent;")
            tail.setAlignment(Qt.AlignmentFlag.AlignRight)
            box.addWidget(tail)

        if mine:
            row.addStretch(1)
            row.addWidget(bubble)
        else:
            row.addWidget(bubble)
            row.addStretch(1)


class Toast(QLabel):
    """浮在窗口底部居中的轻提示。"""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(1)
        self.setGraphicsEffect(self._effect)
        self.hide()

    def show_text(self, text: str, msec: int = 2000):
        self.setText(text)
        self.adjustSize()
        parent = self.parentWidget()
        if parent:
            x = (parent.width() - self.width()) // 2
            y = parent.height() - self.height() - 36
            self.move(max(8, x), max(8, y))
        self.show()
        self.raise_()
        self._timer.start(msec)
