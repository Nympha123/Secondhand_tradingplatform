"""发布商品、商品详情、小易 AI 客服等对话框。"""
import base64

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (QButtonGroup, QDialog, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout,
                             QHBoxLayout, QLabel, QLineEdit, QPushButton, QRadioButton, QScrollArea,
                             QSizePolicy, QTextEdit, QVBoxLayout, QWidget)

from client.ui.visual import ActionButton, DotField, SectionTitle, symbol
from PyQt6.QtGui import QIcon
from client.ui.tasks import TaskRunner
from client.ui.theme import CATEGORY_COLORS, DANGER, MUTED, PRICE, repolish
from client.ui.widgets import (CategoryMark, ChatBubble, Combo, crop_cover, decode_pixmap,
                               fmt_price, hdivider, short_time)


class _BaseDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.tasks = TaskRunner(self)
        self.setModal(True)
        # 对话框的纯色底也铺上极简点线动画（置于内容下方，不挡鼠标）
        self.dot_field = DotField(self)


# ---------------------------------------------------------------- 发布商品
class PublishPage(QWidget):
    """发布二手商品独立页面（主窗口内，不再使用弹窗）。"""

    published = pyqtSignal(int)
    cancel_requested = pyqtSignal()

    def __init__(self, client, meta: dict, parent=None):
        super().__init__(parent)
        self.client = client
        self.tasks = TaskRunner(self)
        self.product_id = None
        self.categories = meta.get("categories") or ["其他"]
        self.conditions = meta.get("conditions") or ["九成新"]
        self.image_b64 = ""
        self.thumb_b64 = ""
        self._estimate = None
        self._build_ui()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(8)
        top = QHBoxLayout()
        self.back_btn = QPushButton()
        self.back_btn.setObjectName("BackIcon")
        self.back_btn.setProperty("role", "ghost")
        self.back_btn.setFixedSize(34, 34)
        self.back_btn.setIcon(QIcon(symbol("返回", 21)))
        self.back_btn.setIconSize(QSize(21, 21))
        self.back_btn.setToolTip("返回")
        self.back_btn.setAccessibleName("返回")
        self.back_btn.setStyleSheet("padding:0px;")
        self.back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_btn.clicked.connect(self.cancel_requested.emit)
        top.addWidget(self.back_btn)
        top.addStretch(1)
        outer.addLayout(top)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        form_body = QWidget()
        form_body.setMaximumWidth(860)
        scroll.setWidget(form_body)
        scroll.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        outer.addWidget(scroll, 1)
        root = QVBoxLayout(form_body)
        root.setContentsMargins(24, 16, 24, 18)
        root.setSpacing(10)

        title = QLabel("发布二手商品")
        title.setObjectName("H1")
        root.addWidget(title)
        sub = QLabel("填写基本信息即可上架，描述不会写可以让 AI 代劳")
        sub.setObjectName("Muted")
        root.addWidget(sub)
        root.addSpacing(4)

        # 登录页式单列纵向布局：名称 → 分类/成色 → 价格 → 标签 → 介绍 → 图片
        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("例如：《信号与系统》第三版 郑君里")
        self.title_input.setMaxLength(40)
        self.title_input.setMinimumHeight(42)
        root.addWidget(self._label("商品名称"))
        root.addWidget(self.title_input)

        class_row = QHBoxLayout()
        class_row.setSpacing(12)
        category_col = QVBoxLayout()
        category_col.setSpacing(4)
        category_col.addWidget(self._label("分类"))
        self.category_box = Combo()
        self.category_box.addItems(self.categories)
        self.category_box.setMinimumHeight(42)
        category_col.addWidget(self.category_box)
        condition_col = QVBoxLayout()
        condition_col.setSpacing(4)
        condition_col.addWidget(self._label("成色"))
        self.condition_box = Combo()
        self.condition_box.addItems(self.conditions)
        self.condition_box.setCurrentText("九成新")
        self.condition_box.setMinimumHeight(42)
        condition_col.addWidget(self.condition_box)
        class_row.addLayout(category_col, 3)
        class_row.addLayout(condition_col, 2)
        root.addLayout(class_row)

        price_head = QHBoxLayout()
        price_head.setSpacing(6)
        price_head.addWidget(self._label("价格"))
        price_head.addStretch(1)
        self.trend_btn = QPushButton("价格走势")
        self.trend_btn.setProperty("role", "link")
        self.trend_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.trend_btn.clicked.connect(self.show_trend)
        price_head.addWidget(self.trend_btn)
        root.addLayout(price_head)
        self.price_box = QDoubleSpinBox()
        self.price_box.setRange(0.0, 100000.0)
        self.price_box.setDecimals(0)
        self.price_box.setSingleStep(5)
        self.price_box.setPrefix("¥ ")
        self.price_box.setMinimumHeight(42)
        root.addWidget(self.price_box)

        self.tags_input = QLineEdit()
        self.tags_input.setPlaceholderText("标签，用逗号分隔，例如：考研,教材（选填）")
        self.tags_input.setMinimumHeight(42)
        root.addWidget(self._label("标签"))
        root.addWidget(self.tags_input)

        root.addWidget(self._label("商品介绍"))
        self.desc_input = QTextEdit()
        self.desc_input.setPlaceholderText("介绍成色、使用时长、配件、交易方式……")
        self.desc_input.setMinimumHeight(130)
        self.desc_input.setMaximumHeight(180)
        root.addWidget(self.desc_input)

        root.addWidget(self._label("商品图片（选填）"))
        img_row = QHBoxLayout()
        img_row.setSpacing(10)
        self.img_preview = QLabel("暂无图片")
        self.img_preview.setFixedSize(120, 68)
        self.img_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.img_preview.setStyleSheet(
            "border:1px dashed #838D8B; border-radius:3px; color:#535B60; font-size:10pt;")
        img_row.addWidget(self.img_preview)
        img_col = QVBoxLayout()
        img_col.setSpacing(4)
        img_btns = QHBoxLayout()
        img_btns.setSpacing(6)
        self.choose_img_btn = QPushButton("选择图片…")
        self.choose_img_btn.setProperty("role", "ghost")
        self.choose_img_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.choose_img_btn.clicked.connect(self.choose_image)
        img_btns.addWidget(self.choose_img_btn)
        self.remove_img_btn = QPushButton("移除")
        self.remove_img_btn.setProperty("role", "link")
        self.remove_img_btn.clicked.connect(self.remove_image)
        self.remove_img_btn.hide()
        img_btns.addWidget(self.remove_img_btn)
        img_btns.addStretch(1)
        img_col.addLayout(img_btns)
        img_col.addStretch(1)
        img_row.addLayout(img_col, 1)
        root.addLayout(img_row)

        # 旧版分散的 AI 按钮保留兼容方法，但新版面只露出统一的「AI 填写」
        self._legacy_ai = QWidget(self)
        self._legacy_ai.hide()
        self.estimate_btn = QPushButton("AI 估价", self._legacy_ai)
        self.estimate_btn.setProperty("role", "ghost")
        self.estimate_btn.clicked.connect(self.estimate_price)
        self.apply_price_btn = QPushButton("采用建议价", self._legacy_ai)
        self.apply_price_btn.clicked.connect(self.apply_estimated_price)
        self.apply_price_btn.hide()
        self.ai_btn = QPushButton("AI 生成描述", self._legacy_ai)
        self.ai_btn.clicked.connect(self.generate_description)
        self.ai_hint = QLabel("", self._legacy_ai)
        self.estimate_label = QLabel("图片可选；填写名称/成色后可用 AI 给一个参考价", self._legacy_ai)
        self.estimate_label.setWordWrap(True)

        self.ai_fill_hint = QLabel("点击右下角 AI 填写，可自动补全价格、标签和介绍。")
        self.ai_fill_hint.setWordWrap(True)
        self.ai_fill_hint.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        root.addWidget(self.ai_fill_hint)

        self.error = QLabel("")
        self.error.setStyleSheet("color:#AA2630; font-size:10pt;")
        self.error.setWordWrap(True)
        root.addWidget(self.error)
        root.addStretch(1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addStretch(1)
        self.ai_fill_btn = QPushButton("AI 填写")
        self.ai_fill_btn.setProperty("role", "ghost")
        self.ai_fill_btn.setIcon(QIcon(symbol("ai", 17)))
        self.ai_fill_btn.setIconSize(QSize(17, 17))
        self.ai_fill_btn.setMinimumHeight(38)
        self.ai_fill_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ai_fill_btn.setToolTip("根据商品名称、分类和成色自动补全价格、标签和介绍")
        self.ai_fill_btn.clicked.connect(self.fill_with_ai)
        buttons.addWidget(self.ai_fill_btn)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self._cancel)
        self.submit = ActionButton("发布")
        self.submit.setFixedWidth(120)
        self.submit.setCursor(Qt.CursorShape.PointingHandCursor)
        self.submit.clicked.connect(self.do_publish)
        buttons.addWidget(cancel)
        buttons.addWidget(self.submit)
        outer.addLayout(buttons)

    @staticmethod
    def _label(text: str) -> QLabel:
        label = QLabel(text)
        label.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        return label

    # ------------------------------------------------------------ 图片
    @staticmethod
    def _encode_jpeg(image: QImage, quality: int) -> bytes:
        from PyQt6.QtCore import QBuffer, QByteArray
        data = QByteArray()
        buf = QBuffer(data)
        buf.open(QBuffer.OpenModeFlag.WriteOnly)
        ok = image.save(buf, "JPEG", quality)
        buf.close()
        return bytes(data) if ok else b""

    def choose_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择商品图片", "", "图片 (*.png *.jpg *.jpeg *.bmp *.webp)")
        if not path:
            return
        image = QImage(path)
        if image.isNull():
            self.error.setText("这张图片无法读取，请换一张")
            return
        if image.width() > 1100 or image.height() > 1100:
            image = image.scaled(1100, 1100, Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
        full = self._encode_jpeg(image, 82)
        thumb_img = image.scaled(300, 300, Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
        thumb = self._encode_jpeg(thumb_img, 78)
        if not full or not thumb:
            self.error.setText("图片编码失败，请换一张")
            return
        self.image_b64 = base64.b64encode(full).decode("ascii")
        self.thumb_b64 = base64.b64encode(thumb).decode("ascii")
        self.img_preview.setStyleSheet("border:1px solid #E1E4EE; border-radius:3px;")
        self.img_preview.setPixmap(crop_cover(QPixmap.fromImage(thumb_img), 118, 66))
        self.choose_img_btn.setText("更换图片")
        self.remove_img_btn.show()
        self.error.clear()

    def remove_image(self):
        self.image_b64 = ""
        self.thumb_b64 = ""
        self.img_preview.setPixmap(QPixmap())
        self.img_preview.setText("暂无图片")
        self.img_preview.setStyleSheet(
            "border:1px dashed #838D8B; border-radius:3px; color:#535B60; font-size:10pt;")
        self.choose_img_btn.setText("选择图片…")
        self.remove_img_btn.hide()

    # ------------------------------------------------------------ AI 估价
    def estimate_price(self):
        title = self.title_input.text().strip()
        if not title:
            self.error.setText("请先填写商品名称，AI 才能估价")
            return
        self.estimate_btn.setEnabled(False)
        self.estimate_btn.setText("估价中…")
        payload = {"title": title, "category": self.category_box.currentText(),
                   "condition": self.condition_box.currentText(),
                   "description": self.desc_input.toPlainText().strip()}
        self.tasks.run(lambda: self.client.call("ai.estimate", **payload),
                       self._on_estimated, self._on_estimate_error)

    def _on_estimated(self, data):
        self.estimate_btn.setEnabled(True)
        self.estimate_btn.setText("AI 估价")
        self._estimate = data
        src = "AI" if data.get("source") == "ai" else "本地参考"
        self.estimate_label.setText(
            f"建议价 ¥{data.get('low')} – ¥{data.get('high')}（{src}）· {data.get('reason', '')}")
        self.estimate_label.setStyleSheet("color:#334155; font-size:10pt;")
        self.apply_price_btn.show()

    def _on_estimate_error(self, code, message):
        self.estimate_btn.setEnabled(True)
        self.estimate_btn.setText("AI 估价")
        self.estimate_label.setText(message)

    def apply_estimated_price(self):
        if not self._estimate:
            return
        mid = (float(self._estimate["low"]) + float(self._estimate["high"])) / 2
        self.price_box.setValue(round(mid))

    def show_trend(self):
        title = self.title_input.text().strip()
        if not title:
            self.error.setText("请先填写商品名称，才能生成价格走势")
            return
        self.trend_btn.setEnabled(False)
        self.trend_btn.setText("分析中…")
        payload = {"title": title, "category": self.category_box.currentText(),
                   "condition": self.condition_box.currentText(),
                   "description": self.desc_input.toPlainText().strip()}
        self.tasks.run(lambda: self.client.call("ai.price_trend", **payload),
                       self._on_trend, self._on_trend_error)

    def _on_trend(self, data):
        self.trend_btn.setEnabled(True)
        self.trend_btn.setText("价格走势")
        self._trend = data
        dlg = PriceTrendDialog(data, self)
        dlg.exec()

    def _on_trend_error(self, code, message):
        self.trend_btn.setEnabled(True)
        self.trend_btn.setText("价格走势")
        self.estimate_label.setText(message)

    def generate_description(self):
        title = self.title_input.text().strip()
        if not title:
            self.error.setText("请先填写商品名称，AI 才知道要写什么")
            return
        self.error.clear()
        self.ai_btn.setEnabled(False)
        self.ai_btn.setText("生成中…")
        payload = {
            "title": title,
            "category": self.category_box.currentText(),
            "condition": self.condition_box.currentText(),
            "price": self.price_box.value(),
        }
        self.tasks.run(lambda: self.client.call("ai.describe", **payload),
                       self._on_described, self._on_ai_error)

    def _on_described(self, data):
        self.ai_btn.setEnabled(True)
        self.ai_btn.setText("AI 生成描述")
        self.desc_input.setPlainText(data.get("description", ""))
        source = "AI 生成" if data.get("source") == "ai" else "本地模板（未配置 API Key）"
        self.ai_hint.setText(source)

    def _on_ai_error(self, code, message):
        self.ai_btn.setEnabled(True)
        self.ai_btn.setText("AI 生成描述")
        self.ai_hint.setText(message)

    # ------------------------------------------------------------ 一键 AI 填写
    def fill_with_ai(self):
        title = self.title_input.text().strip()
        if not title:
            self.error.setText("请先填写商品名称，AI 才能填写")
            return
        self.error.clear()
        self.ai_fill_btn.setEnabled(False)
        self.ai_fill_btn.setText("AI 填写中…")
        self.ai_fill_hint.setText("AI 正在根据商品名称、分类和成色补全价格、标签和介绍…")
        payload = {
            "title": title,
            "category": self.category_box.currentText(),
            "condition": self.condition_box.currentText(),
        }
        self.tasks.run(lambda: self.client.call("ai.fill", **payload),
                       self._on_filled, self._on_fill_error)

    def _on_filled(self, data):
        self.ai_fill_btn.setEnabled(True)
        self.ai_fill_btn.setText("AI 填写")
        try:
            price = float(data.get("price") or 0)
        except (TypeError, ValueError):
            price = 0
        if price > 0:
            self.price_box.setValue(min(100000.0, price))
        self.tags_input.setText(str(data.get("tags") or ""))
        self.desc_input.setPlainText(str(data.get("description") or ""))
        if data.get("source") == "ai":
            self.ai_fill_hint.setText("AI 已填写价格、标签和介绍，请核对后发布。")
        else:
            self.ai_fill_hint.setText("已用本地参考补全价格、标签和介绍（AI 未启用或暂不可用），请核对后发布。")

    def _on_fill_error(self, code, message):
        self.ai_fill_btn.setEnabled(True)
        self.ai_fill_btn.setText("AI 填写")
        self.ai_fill_hint.setText(message or "AI 填写失败，请稍后重试")

    def do_publish(self):
        title = self.title_input.text().strip()
        if len(title) < 2:
            self.error.setText("商品名称至少 2 个字")
            return
        self.error.clear()
        self.submit.setEnabled(False)
        self.submit.setText("发布中…")
        payload = {
            "title": title,
            "description": self.desc_input.toPlainText().strip(),
            "price": self.price_box.value(),
            "category": self.category_box.currentText(),
            "condition": self.condition_box.currentText(),
            "tags": self.tags_input.text().strip(),
        }
        if self.image_b64:
            payload["image_b64"] = self.image_b64
            payload["thumb_b64"] = self.thumb_b64
        self.tasks.run(lambda: self.client.call("product.publish", **payload),
                       self._on_published, self._on_publish_error)

    def _on_published(self, data):
        self.product_id = int(data.get("product_id") or 0)
        self._reset_fields()
        self.published.emit(self.product_id)

    def _on_publish_error(self, code, message):
        self.submit.setEnabled(True)
        self.submit.setText("发布")
        self.error.setText(message)

    def _cancel(self):
        self.cancel_requested.emit()

    def set_meta(self, meta: dict):
        """主窗口拿到 meta 后刷新分类/成色下拉框，并尽量保留当前选择。"""
        categories = list((meta or {}).get("categories") or ["其他"])
        conditions = list((meta or {}).get("conditions") or ["九成新"])
        self.categories = categories
        self.conditions = conditions
        current_category = self.category_box.currentText()
        current_condition = self.condition_box.currentText()
        self.category_box.blockSignals(True)
        self.category_box.clear()
        self.category_box.addItems(categories)
        idx = self.category_box.findText(current_category)
        self.category_box.setCurrentIndex(idx if idx >= 0 else 0)
        self.category_box.blockSignals(False)
        self.condition_box.blockSignals(True)
        self.condition_box.clear()
        self.condition_box.addItems(conditions)
        idx = self.condition_box.findText(current_condition)
        if idx < 0:
            idx = self.condition_box.findText("九成新")
        self.condition_box.setCurrentIndex(idx if idx >= 0 else 0)
        self.condition_box.blockSignals(False)

    def reset(self):
        self.product_id = None
        self._reset_fields()

    def prepare(self, meta=None):
        if meta:
            self.set_meta(meta)
        self.reset()

    def _reset_fields(self):
        self.title_input.clear()
        self.category_box.setCurrentIndex(0)
        idx = self.condition_box.findText("九成新")
        self.condition_box.setCurrentIndex(idx if idx >= 0 else 0)
        self.price_box.setValue(0.0)
        self.tags_input.clear()
        self.desc_input.clear()
        self._estimate = None
        self.estimate_label.setText("图片可选；填写名称/成色后可用 AI 给一个参考价")
        self.estimate_label.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        self.apply_price_btn.hide()
        self.ai_hint.clear()
        self.ai_btn.setEnabled(True)
        self.ai_btn.setText("AI 生成描述")
        self.estimate_btn.setEnabled(True)
        self.estimate_btn.setText("AI 估价")
        self.trend_btn.setEnabled(True)
        self.trend_btn.setText("价格走势")
        self.ai_fill_btn.setEnabled(True)
        self.ai_fill_btn.setText("AI 填写")
        self.ai_fill_hint.setText("点击右下角 AI 填写，可自动补全价格、标签和介绍。")
        self.submit.setEnabled(True)
        self.submit.setText("发布")
        self.error.clear()
        self.remove_image()


# ---------------------------------------------------------------- 商品详情
class DetailPage(QWidget):
    """商品详情独立页面：替代主内容区，不再弹窗；参考闲鱼详情的大图左右布局。"""

    changed = pyqtSignal()
    loaded = pyqtSignal(dict)
    back_requested = pyqtSignal()
    purchased = pyqtSignal(str)

    COVER_SIZE = 360

    def __init__(self, client, product_id=0, parent=None):
        super().__init__(parent)
        self.client = client
        self.product_id = int(product_id or 0)
        self.product = None
        self.is_owner = False
        self.is_guest = not bool(getattr(client, "token", None))
        self.tasks = TaskRunner(self)
        self._build()
        if self.product_id:
            self.reload()

    def show_product(self, product_id):
        self.product_id = int(product_id)
        self.product = None
        self.is_owner = False
        self.reload()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        top = QHBoxLayout()
        self.back_btn = QPushButton()
        self.back_btn.setObjectName("BackIcon")
        self.back_btn.setProperty("role", "ghost")
        self.back_btn.setFixedSize(34, 34)
        self.back_btn.setIcon(QIcon(symbol("返回", 21)))
        self.back_btn.setIconSize(QSize(21, 21))
        self.back_btn.setToolTip("返回")
        self.back_btn.setAccessibleName("返回")
        self.back_btn.setStyleSheet("padding:0px;")
        self.back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_btn.clicked.connect(self.back_requested.emit)
        top.addWidget(self.back_btn)
        top.addStretch(1)
        root.addLayout(top)

        self.page_scroll = QScrollArea(self)
        self.page_scroll.setWidgetResizable(True)
        self.page_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.page_scroll.setStyleSheet(
            "QScrollArea {border:none;background:transparent;}"
            "QScrollArea > QWidget > QWidget {background:transparent;}")
        # 整页内容（卖家条 + 大图 + 右侧介绍 + 留言）都放在同一个白色卡片里
        content = QFrame()
        content.setObjectName("DetailCard")
        content.setStyleSheet(
            "#DetailCard {background:#FFFFFF;border:1px solid #E3E7E2;border-radius:4px;}")
        croot = QVBoxLayout(content)
        croot.setContentsMargins(18, 14, 18, 16)
        croot.setSpacing(14)

        # 卖家信息条（参考闲鱼顶部卖家信息）
        self.seller_panel = QWidget()
        seller_layout = QHBoxLayout(self.seller_panel)
        seller_layout.setContentsMargins(0, 0, 0, 0)
        seller_layout.setSpacing(10)
        self.seller_avatar = QLabel("—")
        self.seller_avatar.setFixedSize(40, 40)
        self.seller_avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.seller_avatar.setStyleSheet(
            "background:#ECEFEB;color:#181B1D;border-radius:10px;"
            "font-weight:700;font-size:13pt;")
        seller_layout.addWidget(self.seller_avatar)
        seller_text = QVBoxLayout()
        seller_text.setSpacing(1)
        self.seller_name = QLabel("—")
        self.seller_name.setStyleSheet("font-weight:700;font-size:12pt;")
        self.seller_meta = QLabel("")
        self.seller_meta.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        seller_text.addWidget(self.seller_name)
        seller_text.addWidget(self.seller_meta)
        seller_layout.addLayout(seller_text)
        seller_layout.addStretch(1)
        croot.addWidget(self.seller_panel)

        body = QHBoxLayout()
        body.setSpacing(24)

        # 左列：大图（参考闲鱼大图）
        left = QVBoxLayout()
        left.setSpacing(10)
        self.cover_holder = QWidget()
        self.cover_holder.setFixedSize(self.COVER_SIZE, self.COVER_SIZE)
        cover_layout = QVBoxLayout(self.cover_holder)
        cover_layout.setContentsMargins(0, 0, 0, 0)
        cover_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.mark = CategoryMark("其他", 200)
        cover_layout.addWidget(self.mark)
        left.addWidget(self.cover_holder)
        left.addStretch(1)
        body.addLayout(left)

        # 右列：价格 → 标题 → 标签 → 描述 → 收藏/卖家操作
        right = QVBoxLayout()
        right.setSpacing(10)

        price_row = QHBoxLayout()
        self.price_label = QLabel("¥ 0")
        self.price_label.setStyleSheet(f"color:{PRICE}; font-size:26pt; font-weight:700;")
        price_row.addWidget(self.price_label)
        price_row.addStretch(1)
        self.views_label = QLabel("")
        self.views_label.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        price_row.addWidget(self.views_label, 0, Qt.AlignmentFlag.AlignBottom)
        right.addLayout(price_row)

        self.title_label = QLabel("加载中…")
        self.title_label.setObjectName("H1")
        self.title_label.setWordWrap(True)
        right.addWidget(self.title_label)

        right.addWidget(hdivider())

        self.desc_label = QLabel("")
        self.desc_label.setWordWrap(True)
        self.desc_label.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.desc_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.desc_label.setStyleSheet("font-size:11pt; line-height:1.6;")
        right.addWidget(self.desc_label)
        right.addStretch(1)

        actions = QHBoxLayout()
        actions.addStretch(1)
        self.buy_btn = ActionButton("立即购买")
        self.buy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.buy_btn.clicked.connect(self.buy_now)
        self.buy_btn.hide()
        actions.addWidget(self.buy_btn)
        self.ai_assess_btn = QPushButton("AI评估")
        self.ai_assess_btn.setProperty("role", "ghost")
        self.ai_assess_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ai_assess_btn.setToolTip("AI 识图并结合商品介绍生成总结")
        self.ai_assess_btn.clicked.connect(self.assess_product)
        actions.addWidget(self.ai_assess_btn)
        self.fav_btn = QPushButton("收藏")
        self.fav_btn.setProperty("role", "ghost")
        self.fav_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.fav_btn.clicked.connect(self.toggle_favorite)
        actions.addWidget(self.fav_btn)
        self.status_btn = QPushButton("标记已预订")
        self.status_btn.setProperty("role", "ghost")
        self.status_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.status_btn.clicked.connect(self._on_status_clicked)
        self.status_btn.hide()
        actions.addWidget(self.status_btn)
        self.delete_btn = QPushButton("下架商品")
        self.delete_btn.setProperty("role", "danger")
        self.delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.delete_btn.clicked.connect(self.delete_product)
        self.delete_btn.hide()
        actions.addWidget(self.delete_btn)
        right.addLayout(actions)

        self.ai_assess_panel = QFrame()
        self.ai_assess_panel.setObjectName("AIReview")
        self.ai_assess_panel.setStyleSheet(
            "#AIReview {background:#F4F7F2;border:1px solid #DCE4D9;border-radius:4px;}")
        review_layout = QVBoxLayout(self.ai_assess_panel)
        review_layout.setContentsMargins(12, 10, 12, 10)
        review_layout.setSpacing(4)
        self.ai_assess_title = QLabel("AI 评估")
        self.ai_assess_title.setStyleSheet("font-weight:700;font-size:10.5pt;")
        review_layout.addWidget(self.ai_assess_title)
        self.ai_assess_label = QLabel("")
        self.ai_assess_label.setWordWrap(True)
        self.ai_assess_label.setStyleSheet("font-size:10.5pt;")
        self.ai_assess_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        review_layout.addWidget(self.ai_assess_label)
        self.ai_assess_note = QLabel("")
        self.ai_assess_note.setWordWrap(True)
        self.ai_assess_note.setStyleSheet(f"color:{MUTED};font-size:9.5pt;")
        review_layout.addWidget(self.ai_assess_note)
        self.ai_assess_panel.hide()
        right.addWidget(self.ai_assess_panel)
        body.addLayout(right, 1)
        croot.addLayout(body)

        # 留言咨询区（放在主图下方，类似参考图的下方互动区；不加独立白框，与外层同一白卡）
        msg_panel = QWidget()
        msg_box = QVBoxLayout(msg_panel)
        msg_box.setContentsMargins(0, 0, 0, 0)
        msg_box.setSpacing(8)

        msg_head = QHBoxLayout()
        msg_title = QLabel("留言咨询")
        msg_title.setStyleSheet("font-weight:700;font-size:11pt;")
        msg_head.addWidget(msg_title)
        self.msg_count = QLabel("0 条")
        self.msg_count.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        msg_head.addWidget(self.msg_count)
        msg_head.addStretch(1)
        self.sentiment_hint = QLabel("")
        self.sentiment_hint.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        msg_head.addWidget(self.sentiment_hint)
        msg_box.addLayout(msg_head)

        self.msg_scroll = QScrollArea()
        self.msg_scroll.setWidgetResizable(True)
        self.msg_scroll.setMinimumHeight(150)
        self.msg_scroll.setStyleSheet("QScrollArea {border:none;background:transparent;}"
                                      "QScrollArea > QWidget > QWidget {background:transparent;}")
        self.msg_holder = QWidget()
        self.msg_layout = QVBoxLayout(self.msg_holder)
        self.msg_layout.setContentsMargins(0, 0, 0, 0)
        self.msg_layout.setSpacing(2)
        self.msg_layout.addStretch(1)
        self.msg_scroll.setWidget(self.msg_holder)
        msg_box.addWidget(self.msg_scroll, 1)

        row = QHBoxLayout()
        self.msg_input = QLineEdit()
        self.msg_input.setPlaceholderText("问问成色、配件、能不能便宜…")
        self.msg_input.returnPressed.connect(self.send_message)
        self.send_btn = ActionButton("发送")
        self.send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_btn.clicked.connect(self.send_message)
        row.addWidget(self.msg_input, 1)
        row.addWidget(self.send_btn)
        msg_box.addLayout(row)
        croot.addWidget(msg_panel, 1)

        self.page_scroll.setWidget(content)
        root.addWidget(self.page_scroll, 1)

    # ------------------------------------------------------------------ 数据
    def reload(self):
        self.tasks.run(lambda: self.client.call("product.get", product_id=self.product_id),
                       self._on_loaded, self._on_error)

    def _on_loaded(self, data):
        product = data.get("product") or {}
        self.product = product
        self.ai_assess_btn.setEnabled(True)
        self.ai_assess_btn.setText("AI评估")
        self.ai_assess_panel.hide()
        self.ai_assess_title.setText("AI 评估")
        self.ai_assess_label.setText("")
        self.ai_assess_note.setText("")
        layout = self.cover_holder.layout()
        if layout is not None:
            layout.removeWidget(self.mark)
            self.mark.deleteLater()
        img = decode_pixmap(product.get("image") or product.get("thumb") or "")
        if img is not None:
            self.mark = QLabel()
            self.mark.setFixedSize(self.COVER_SIZE, self.COVER_SIZE)
            self.mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.mark.setPixmap(crop_cover(img, self.COVER_SIZE, self.COVER_SIZE))
            self.mark.setStyleSheet("background:transparent;")
        else:
            self.mark = CategoryMark(product.get("category", "其他"), 200)
        self.cover_holder.layout().addWidget(self.mark, 0, Qt.AlignmentFlag.AlignCenter)

        self.title_label.setText(product.get("title", ""))
        self.price_label.setText(fmt_price(product.get("price")))
        self.views_label.setText(f"{product.get('views', 0)} 次浏览 · {short_time(product.get('created_at', ''))}")
        seller = product.get("seller") or {}
        seller_nickname = seller.get("nickname", "—")
        self.seller_name.setText(seller_nickname)
        self.seller_meta.setText(f"{product.get('category', '')} · {product.get('condition', '')}")
        self.seller_avatar.setText((seller_nickname or "?")[0])
        self.desc_label.setText(product.get("description") or "卖家没有填写描述。")

        status_now = product.get("status", "on_sale")
        self.is_owner = bool(product.get("is_owner")) and not self.is_guest
        if self.is_guest:
            self.fav_btn.setText("登录后可收藏")
            self.fav_btn.setEnabled(False)
            self.fav_btn.setToolTip("游客模式仅支持浏览，登录后可收藏、留言")
            self.fav_btn.setIcon(QIcon(symbol("我的收藏", 17, "#181B1D", False)))
        else:
            self.fav_btn.setText("已收藏" if product.get("favorited") else "收藏")
            self.fav_btn.setEnabled(True)
            self.fav_btn.setProperty("on", bool(product.get("favorited")))
            self.fav_btn.setIcon(QIcon(symbol("我的收藏", 17, "white" if product.get("favorited") else "#181B1D", bool(product.get("favorited")))))
            repolish(self.fav_btn)
        self.delete_btn.setVisible(self.is_owner)
        next_map = {"on_sale": ("reserved", "标记已预订"), "reserved": ("sold", "标记已售出"),
                    "sold": ("on_sale", "重新上架")}
        self._next_status, next_label = next_map.get(status_now, next_map["on_sale"])
        self.status_btn.setText(next_label)
        self.status_btn.setVisible(self.is_owner)
        # 非卖家、已登录且商品仍在售时显示「立即购买」（虚拟支付）
        self.buy_btn.setVisible(not self.is_owner and not self.is_guest and status_now == "on_sale")
        self.loaded.emit(product)
        if self.is_guest:
            self.msg_input.setEnabled(False)
            self.send_btn.setEnabled(False)
            self.msg_input.setPlaceholderText("登录后可查看留言并咨询卖家")
            self.msg_count.setText("登录后可见")
            self.sentiment_hint.setText("游客模式：仅支持浏览商品详情")
            return
        if self.is_owner:
            self.msg_input.setPlaceholderText("回复买家的留言…")
        self.load_messages()

    def _on_error(self, code, message):
        self.title_label.setText("加载失败")
        self.desc_label.setText(message)

    def assess_product(self):
        if not self.product:
            return
        self.ai_assess_btn.setEnabled(False)
        self.ai_assess_btn.setText("AI评估中…")
        self.ai_assess_title.setText("AI 评估")
        self.ai_assess_label.setText("正在识别商品图片，并结合卖家介绍生成总结…")
        self.ai_assess_note.setText("")
        self.ai_assess_panel.show()
        self.tasks.run(
            lambda: self.client.call("ai.assess", product_id=self.product_id),
            self._on_assessed, self._on_assess_error)

    def _on_assessed(self, data):
        self.ai_assess_btn.setEnabled(True)
        self.ai_assess_btn.setText("AI评估")
        summary = str(data.get("summary") or "").strip()
        source = str(data.get("source") or "local")
        saw_image = bool(data.get("saw_image"))
        if saw_image and source == "ai":
            self.ai_assess_title.setText("AI 评估 · 已识图")
        elif source == "ai":
            self.ai_assess_title.setText("AI 评估")
        else:
            self.ai_assess_title.setText("AI 评估 · 参考")
        self.ai_assess_label.setText(summary or "AI 暂时没有返回内容，请稍后重试")
        note = str(data.get("note") or "")
        if not note and source != "ai":
            note = "当前未启用 AI，已根据文字信息生成参考总结。"
        self.ai_assess_note.setText(note)
        self.ai_assess_note.setVisible(bool(note))
        self.ai_assess_panel.show()

    def _on_assess_error(self, code, message):
        self.ai_assess_btn.setEnabled(True)
        self.ai_assess_btn.setText("AI评估")
        self.ai_assess_title.setText("AI 评估")
        self.ai_assess_label.setText("评估失败，请稍后重试")
        self.ai_assess_note.setText(str(message or ""))
        self.ai_assess_note.setVisible(bool(message))
        self.ai_assess_panel.show()

    # ------------------------------------------------------------------ 留言
    def load_messages(self):
        if getattr(self, "is_guest", False):
            return
        self.tasks.run(lambda: self.client.call("message.list", product_id=self.product_id),
                       self._on_messages, lambda c, m: None)

    def _on_messages(self, data):
        items = data.get("items") or []
        self.msg_count.setText(f"{len(items)} 条")
        owner = getattr(self, "is_owner", False)
        can_send = bool(items) or not owner
        self.msg_input.setEnabled(can_send)
        self.send_btn.setEnabled(can_send)
        if owner and not items:
            self.msg_input.setPlaceholderText("还没有买家留言，暂时不能回复")
        while self.msg_layout.count() > 1:
            item = self.msg_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not items:
            text = ("还没有买家留言，有人咨询后可以在这里回复" if owner
                    else "还没有留言，来问问成色、配件或价格吧")
            hint = QLabel(text)
            hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
            hint.setStyleSheet(f"color:{MUTED}; font-size:10pt; padding:10px 2px;")
            self.msg_layout.insertStretch(self.msg_layout.count() - 1)
            self.msg_layout.insertWidget(self.msg_layout.count() - 1, hint)
        for msg in items:
            meta = short_time(msg.get("created_at", ""))
            bubble = ChatBubble(msg.get("content", ""), bool(msg.get("mine")),
                                msg.get("from_nickname", ""), meta)
            self.msg_layout.insertWidget(self.msg_layout.count() - 1, bubble)
        self._scroll_bottom(self.msg_scroll)

    def send_message(self):
        if getattr(self, "is_guest", False):
            return
        content = self.msg_input.text().strip()
        if not content:
            return
        if not self.product:
            return
        self.send_btn.setEnabled(False)
        self.send_btn.setText("发送中")
        self.tasks.run(
            lambda: self.client.call("message.send", product_id=self.product_id, content=content),
            self._on_sent, self._on_send_error)

    def _on_sent(self, data):
        self.send_btn.setEnabled(True)
        self.send_btn.setText("发送")
        self.msg_input.clear()
        sentiment = data.get("sentiment") or {}
        if sentiment:
            self.sentiment_hint.setText(
                f"本条留言情感：{sentiment.get('label', '')}（{sentiment.get('score', 0):.2f}）")
        self.load_messages()

    def _on_send_error(self, code, message):
        self.send_btn.setEnabled(True)
        self.send_btn.setText("发送")
        self.sentiment_hint.setText(message)

    @staticmethod
    def _scroll_bottom(area: QScrollArea):
        QTimer.singleShot(0, lambda: area.verticalScrollBar().setValue(
            area.verticalScrollBar().maximum()))

    # ------------------------------------------------------------------ 操作
    def toggle_favorite(self):
        if getattr(self, "is_guest", False) or not self.product:
            return
        self.fav_btn.setEnabled(False)

        def done(data):
            self.fav_btn.setEnabled(True)
            on = bool(data.get("favorited"))
            self.fav_btn.setText("已收藏" if on else "收藏")
            self.fav_btn.setProperty("on", on)
            self.fav_btn.setIcon(QIcon(symbol("我的收藏", 17, "white" if on else "#181B1D", on)))
            repolish(self.fav_btn)
            self.product["favorited"] = on
            self.changed.emit()

        self.tasks.run(lambda: self.client.call("favorite.toggle", product_id=self.product_id),
                       done, lambda c, m: self.fav_btn.setEnabled(True))

    def _on_status_clicked(self):
        """标记售出时先选择成交买家，生成交易历史；其他状态流转沿用原逻辑。"""
        if not self.is_owner or not self.product:
            return
        if self._next_status == "sold":
            dialog = BuyerDialog(self.client, self.product_id, self)
            if dialog.exec():
                self.changed.emit()
                self.reload()
            return
        self.change_status()

    def buy_now(self):
        """买家虚拟支付购买：确认后生成交易并把商品标记为已售出。"""
        if self.is_guest or self.is_owner or not self.product:
            return
        if self.product.get("status") != "on_sale":
            return
        dialog = BuyDialog(self.client, self.product, self)
        if dialog.exec():
            self.changed.emit()
            self.purchased.emit("支付成功，交易已记录到「交易历史」")
            self.reload()

    def change_status(self):
        """卖家流转商品状态：在售 → 已预订 → 已售出 → 重新上架。"""
        if not self.is_owner:
            return
        self.status_btn.setEnabled(False)

        def done(data):
            self.status_btn.setEnabled(True)
            self.changed.emit()
            self.reload()

        self.tasks.run(
            lambda: self.client.call("product.set_status", product_id=self.product_id,
                                     status=self._next_status),
            done, lambda c, m: self.status_btn.setEnabled(True))

    def delete_product(self):
        self.tasks.run(lambda: self.client.call("product.delete", product_id=self.product_id),
                       self._on_deleted, lambda c, m: None)

    def _on_deleted(self, data):
        self.changed.emit()
        self.back_requested.emit()


class BuyDialog(QDialog):
    """买家虚拟支付确认框：不会真实扣款，确认后生成交易历史。"""

    def __init__(self, client, product, parent=None):
        super().__init__(parent)
        self.client = client
        self.product = dict(product or {})
        self.product_id = int(self.product.get("id") or 0)
        self.transaction_id = 0
        self.tasks = TaskRunner(self)
        self._busy = False
        self.setWindowTitle("确认购买")
        self.setModal(True)
        self.setMinimumWidth(420)
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(10)
        title = QLabel("确认购买")
        title.setStyleSheet("font-size:13pt;font-weight:700;")
        root.addWidget(title)
        name = QLabel(self.product.get("title", ""))
        name.setTextFormat(Qt.TextFormat.PlainText)
        name.setWordWrap(True)
        name.setStyleSheet("font-size:11pt;font-weight:600;")
        root.addWidget(name)
        price = QLabel(fmt_price(self.product.get("price", 0)))
        price.setStyleSheet(f"color:{PRICE};font-size:24pt;font-weight:700;")
        root.addWidget(price)
        current_coins = (getattr(client, "user", None) or {}).get("coins")
        if current_coins is None:
            method_text = "支付方式：硬币余额（虚拟支付，不会真实扣款）"
        else:
            method_text = (f"支付方式：硬币余额（当前 {current_coins} 硬币；"
                           "虚拟支付，不会真实扣款）")
        method = QLabel(method_text)
        method.setWordWrap(True)
        method.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        root.addWidget(method)
        self.error = QLabel("")
        self.error.setWordWrap(True)
        self.error.setStyleSheet(f"color:{DANGER};font-size:10pt;")
        root.addWidget(self.error)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setProperty("role", "ghost")
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        self.pay_btn = ActionButton("确认支付 " + fmt_price(self.product.get("price", 0)))
        self.pay_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pay_btn.clicked.connect(self._pay)
        buttons.addWidget(self.pay_btn)
        root.addLayout(buttons)

    def _pay(self):
        if self._busy:
            return
        self._busy = True
        self.pay_btn.setEnabled(False)
        self.pay_btn.setText("支付中…")
        self.error.setText("")
        self.tasks.run(lambda: self.client.call("trade.buy", product_id=self.product_id),
                       self._done, self._fail)

    def _done(self, data):
        self.transaction_id = int(data.get("transaction_id") or 0)
        self.accept()

    def _fail(self, code, message):
        self._busy = False
        self.pay_btn.setEnabled(True)
        self.pay_btn.setText("确认支付 " + fmt_price(self.product.get("price", 0)))
        self.error.setText(message)


class BuyerDialog(QDialog):
    """卖家标记售出前选择成交买家：优先选留言/收藏过的人，也可输入数字 ID。"""

    def __init__(self, client, product_id, parent=None):
        super().__init__(parent)
        self.client = client
        self.product_id = int(product_id)
        self.buyer_id = 0
        self.transaction_id = 0
        self.tasks = TaskRunner(self)
        self.setWindowTitle("选择成交买家")
        self.setModal(True)
        self.setMinimumWidth(440)
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(10)
        title = QLabel("谁买走了这件商品？")
        title.setStyleSheet("font-size:13pt;font-weight:700;")
        root.addWidget(title)
        hint = QLabel("确认后商品会标记为已售出，并生成买卖双方的交易历史。")
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        root.addWidget(hint)
        self.list_holder = QWidget()
        self.list_layout = QVBoxLayout(self.list_holder)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(3)
        root.addWidget(self.list_holder)
        self.loading = QLabel("正在加载留言/收藏过这件商品的买家…")
        self.loading.setWordWrap(True)
        self.loading.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        root.addWidget(self.loading)
        self.id_input = QLineEdit()
        self.id_input.setPlaceholderText("或者直接输入成交买家的数字 ID，例如 100002")
        self.id_input.returnPressed.connect(self._confirm)
        root.addWidget(self.id_input)
        self.error = QLabel("")
        self.error.setWordWrap(True)
        self.error.setStyleSheet(f"color:{DANGER};font-size:10pt;")
        root.addWidget(self.error)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setProperty("role", "ghost")
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        self.ok_btn = ActionButton("确认售出")
        self.ok_btn.clicked.connect(self._confirm)
        buttons.addWidget(self.ok_btn)
        root.addLayout(buttons)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self.tasks.run(lambda: self.client.call("trade.candidates", product_id=self.product_id),
                       self._on_candidates, self._on_fail)

    def _on_candidates(self, data):
        items = data.get("items") or []
        for old in list(self._group.buttons()):
            self._group.removeButton(old)
            old.deleteLater()
        if not items:
            self.loading.setText("还没有人留言或收藏这件商品，请在下面输入买家数字 ID。")
            self.loading.show()
            return
        self.loading.hide()
        for item in items:
            rb = QRadioButton(
                f"{item.get('nickname', '')}  @{item.get('username', '')}  "
                f"· 留言 {item.get('message_count', 0)} · 收藏 {item.get('favorite_count', 0)}")
            rb.setProperty("buyer_id", int(item.get("id") or 0))
            rb.setStyleSheet("font-size:10pt;padding:3px;")
            self._group.addButton(rb)
            self.list_layout.addWidget(rb)
        first = self._group.buttons()[0] if self._group.buttons() else None
        if first is not None:
            first.setChecked(True)

    def _on_fail(self, code, message):
        self.loading.setText("买家列表加载失败：" + message)
        self.loading.show()

    def _confirm(self):
        buyer_id = 0
        checked = self._group.checkedButton()
        if checked is not None:
            buyer_id = int(checked.property("buyer_id") or 0)
        text = self.id_input.text().strip()
        if text:
            if not text.isdigit():
                self.error.setText("买家 ID 应为纯数字，例如 100002")
                return
            buyer_id = int(text)
        if not buyer_id:
            self.error.setText("请选择一位买家，或输入买家数字 ID")
            return
        self.error.setText("正在确认成交…")
        self.ok_btn.setEnabled(False)
        self.tasks.run(
            lambda: self.client.call("trade.create", product_id=self.product_id, buyer_id=buyer_id),
            self._done, self._fail)

    def _done(self, data):
        self.transaction_id = int(data.get("transaction_id") or 0)
        self.buyer_id = int(data.get("buyer_id") or 0)
        self.accept()

    def _fail(self, code, message):
        self.ok_btn.setEnabled(True)
        self.error.setText(message)


class DetailDialog(_BaseDialog):
    """兼容旧脚本/测试的商品详情对话框包装；主导航实际使用 DetailPage。"""

    def __init__(self, client, product_id, parent=None):
        super().__init__(parent)
        self.setWindowTitle("商品详情")
        self.setMinimumSize(860, 640)
        self.resize(900, min(720, self.screen().availableGeometry().height() - 50))
        self.page = DetailPage(client, product_id, self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.page)
        self.page.back_requested.connect(self.accept)

    def __getattr__(self, name):
        page = self.__dict__.get("page")
        if page is not None:
            return getattr(page, name)
        raise AttributeError(name)


# ---------------------------------------------------------------- 小易 AI 客服
class AssistantPage(QWidget):
    """小易 AI 客服独立页面（首页/我的消息同级的侧栏页面，不再是悬浮窗）。"""

    product_requested = pyqtSignal(int)
    _SUGGESTION_RULES = [
        (("当面", "面交", "见面", "自提", "地点", "在哪", "哪里"), [
            "在哪里面交？", "什么时候方便？", "需要当场验货吗？", "可以当面付款吗？"]),
        (("便宜", "价格", "优惠", "砍价", "小刀", "最低", "降价", "多少钱"), [
            "最低多少能出？", "可以包邮吗？", "还有优惠吗？", "能走担保吗？"]),
        (("退货", "退款", "售后", "坏了", "维修", "保修", "质量", "退换"), [
            "有问题能退吗？", "多久内可退换？", "要保留什么凭证？", "能拍下瑕疵吗？"]),
        (("快递", "发货", "邮寄", "运费", "物流", "几天", "多久能到"), [
            "运费谁承担？", "大概几天能到？", "能指定快递吗？", "发货前能拍视频吗？"]),
        (("成色", "瑕疵", "磨损", "新旧", "划痕", "使用痕迹", "用了多久"), [
            "能多拍细节图吗？", "有维修过吗？", "配件齐全吗？", "用了多久了？"]),
        (("付款", "支付", "安全", "骗子", "担保", "定金", "先款"), [
            "能走平台担保吗？", "怎么确认安全？", "可以当面付款吗？", "能先验货吗？"]),
        (("还在", "在售", "卖了", "出售", "库存", "有没有货"), [
            "现在还在吗？", "什么时候能交易？", "能再拍实拍图吗？", "能便宜一点吗？"]),
        ((), ["能便宜一点吗？", "可以当面交易吗？", "现在还在吗？", "能多拍细节图吗？"]),
    ]

    def __init__(self, client, product=None, parent=None):
        super().__init__(parent)
        self.client = client
        self.product = product or {}
        self.tasks = TaskRunner(self)
        self._suggestion_serial = 0
        self._suggestion_topic = None
        self._last_question = ""
        self._suggestion_buttons = []
        self._history = []
        self._build()
        greeting = ("你好，我是小易，校园易物的 AI 助手。交易流程、商品情况、售后规则都可以问我～")
        if self.product.get("title"):
            greeting = (f"你好，我是小易。关于「{self.product['title']}」"
                        "或交易流程，有什么想问的？")
        self._add_bubble(greeting, mine=False, name="小易")
        self._set_suggestions(["怎么当面交易？", "价格能便宜吗？", "可以退货吗？"])

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)
        root.addWidget(SectionTitle("小易"))

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        holder = QWidget()
        self.chat_layout = QVBoxLayout(holder)
        self.chat_layout.setContentsMargins(0, 4, 4, 4)
        self.chat_layout.setSpacing(4)
        self.chat_layout.addStretch(1)
        self.scroll.setWidget(holder)
        root.addWidget(self.scroll, 1)

        quick = QHBoxLayout()
        quick.setSpacing(6)
        self._suggestion_buttons = []
        for _ in range(3):
            btn = QPushButton("")
            btn.setProperty("role", "chip")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, b=btn: self.ask(b.text()))
            quick.addWidget(btn)
            self._suggestion_buttons.append(btn)
        quick.addStretch(1)
        root.addLayout(quick)

        if self.product.get("id"):
            contact_row = QHBoxLayout()
            contact_btn = QPushButton("去给卖家留言提问 →")
            contact_btn.setProperty("role", "link")
            contact_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            contact_btn.clicked.connect(self.open_message)
            contact_row.addWidget(contact_btn)
            contact_row.addStretch(1)
            root.addLayout(contact_row)

        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("输入你的问题…")
        self.input.returnPressed.connect(lambda: self.ask(self.input.text().strip()))
        self.send_btn = ActionButton("发送")
        self.send_btn.setFixedWidth(76)
        self.send_btn.clicked.connect(lambda: self.ask(self.input.text().strip()))
        row.addWidget(self.input, 1)
        row.addWidget(self.send_btn)
        root.addLayout(row)

    def open_message(self):
        """从客服页面跳到该商品的详情页面（由主窗口切换页面）。"""
        if not self.product.get("id"):
            return
        self.product_requested.emit(int(self.product["id"]))

    def ask(self, question: str):
        question = (question or "").strip()
        if not question or not self.send_btn.isEnabled():
            return
        self._last_question = question
        # 把之前的多轮对话带给模型，模型才能理解“那这个呢 / 刚才说的”之类追问
        history = list(self._history[-12:])
        self._history.append({"role": "user", "content": question})
        self._history = self._history[-12:]
        self.input.clear()
        self._add_bubble(question, mine=True)
        self.send_btn.setEnabled(False)
        self.send_btn.setText("…")
        payload = {"question": question, "history": history}
        if self.product.get("id"):
            payload["product_id"] = self.product["id"]
        self.tasks.run(lambda: self.client.call("ai.chat", **payload),
                       self._on_answer, self._on_error)

    def _on_answer(self, data):
        self.send_btn.setEnabled(True)
        self.send_btn.setText("发送")
        answer = data.get("answer", "")
        self._history.append({"role": "assistant", "content": answer})
        self._history = self._history[-12:]
        self._add_bubble(answer, mine=False, name="小易")
        self._update_suggestions(self._last_question, answer)

    def _on_error(self, code, message):
        self.send_btn.setEnabled(True)
        self.send_btn.setText("发送")
        # 没拿到回答的这一轮不留在上下文里（否则下一轮会带着失败的问题）
        if self._history and self._history[-1].get("role") == "user":
            self._history.pop()
        self._add_bubble(message, mine=False, name="小易")
        self._update_suggestions(self._last_question, message)

    def _set_suggestions(self, items):
        for btn, text in zip(self._suggestion_buttons, items):
            btn.setText(text)
            btn.setToolTip(text)
            btn.setVisible(bool(text))

    @classmethod
    def _suggestion_topic_of(cls, text):
        for index, (keys, _) in enumerate(cls._SUGGESTION_RULES):
            if keys and any(k in text for k in keys):
                return index
        return None

    def _update_suggestions(self, question, answer):
        """按这一轮问答的关键词切到相应的追问池，并在同话题下轮换。"""
        topic = self._suggestion_topic_of(question or "")
        if topic is None:
            topic = self._suggestion_topic_of(answer or "")
        if topic is None:
            default_index = len(self._SUGGESTION_RULES) - 1
            topic = self._suggestion_topic if self._suggestion_topic is not None else default_index
        if topic != self._suggestion_topic:
            self._suggestion_topic = topic
            self._suggestion_serial = 0
        pool = self._SUGGESTION_RULES[topic][1]
        offset = self._suggestion_serial
        self._suggestion_serial += 1
        count = len(pool)
        self._set_suggestions([pool[(offset + i) % count] for i in range(3)])

    def _add_bubble(self, text, mine, name=""):
        # 小易页横向空间更充足，长回答允许更宽的气泡，减少频繁折行
        bubble = ChatBubble(text, mine, name, max_width=620)
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, bubble)
        QTimer.singleShot(0, lambda: self.scroll.verticalScrollBar().setValue(
            self.scroll.verticalScrollBar().maximum()))


class AssistantDialog(_BaseDialog):
    """兼容旧调用/脚本的对话框包装；主导航实际使用的是 AssistantPage。"""

    def __init__(self, client, product=None, parent=None):
        super().__init__(parent)
        self.client = client
        self.product = product or {}
        self.setWindowTitle("小易")
        self.setFixedSize(460, 620)
        self.page = AssistantPage(client, product, self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.page)
        # 旧脚本/测试访问的属性转发
        self.chat_layout = self.page.chat_layout
        self.send_btn = self.page.send_btn
        self.input = self.page.input
        self.scroll = self.page.scroll
        self._suggestion_buttons = self.page._suggestion_buttons

    def ask(self, question):
        return self.page.ask(question)


# ---------------------------------------------------------------- 价格走势
class TrendChart(QWidget):
    """手绘双折线图：新品市场价 vs 本商品估价。"""

    def __init__(self, points, parent=None):
        super().__init__(parent)
        self.points = list(points or [])
        self.setMinimumHeight(250)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        left, right, top, bottom = 56, 18, 26, 30
        pw, ph = w - left - right, h - top - bottom
        if pw <= 10 or ph <= 10 or not self.points:
            return
        values = [pt["new"] for pt in self.points] + [pt["used"] for pt in self.points]
        vmax = max(values) * 1.12
        vmin = min(values) * 0.85
        if vmax <= vmin:
            vmax = vmin + 1
        for i in range(5):
            y = top + ph * i / 4
            p.setPen(QPen(QColor("#EDEFF5"), 1))
            p.drawLine(int(left), int(y), int(left + pw), int(y))
            p.setPen(QColor("#7A8194"))
            val = vmax - (vmax - vmin) * i / 4
            p.drawText(QRectF(0, y - 8, left - 8, 16),
                       int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                       f"{val:.0f}")
        n = len(self.points)

        def xy(i, key):
            x = left + (pw * i / max(1, n - 1))
            y = top + ph * (1 - (self.points[i][key] - vmin) / (vmax - vmin))
            return QPointF(x, y)

        p.setPen(QColor("#7A8194"))
        for i, pt in enumerate(self.points):
            cx = left + pw * i / max(1, n - 1)
            p.drawText(QRectF(cx - 24, top + ph + 6, 48, 16),
                       int(Qt.AlignmentFlag.AlignCenter), str(pt.get("month", "")))
        for key, color in (("new", QColor("#1570EF")), ("used", QColor("#F79009"))):
            pen = QPen(color, 2.4)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            pts = [xy(i, key) for i in range(n)]
            for i in range(n - 1):
                p.drawLine(pts[i], pts[i + 1])
            p.setBrush(color)
            for pt in pts:
                p.drawEllipse(pt, 3.6, 3.6)
            p.setBrush(Qt.BrushStyle.NoBrush)
            last = pts[-1]
            p.setPen(color)
            p.drawText(QRectF(last.x() - 46, last.y() - 22, 60, 16),
                       int(Qt.AlignmentFlag.AlignRight), f"¥{self.points[-1][key]}")
        p.setPen(QColor("#1570EF"))
        p.drawText(QRectF(left, 0, 110, 18), int(Qt.AlignmentFlag.AlignLeft), "● 新品市场价")
        p.setPen(QColor("#F79009"))
        p.drawText(QRectF(left + 110, 0, 130, 18), int(Qt.AlignmentFlag.AlignLeft), "● 本商品估价")


class PriceTrendDialog(_BaseDialog):
    def __init__(self, data: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("价格走势参考")
        self.setFixedSize(620, 520)
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 16)
        root.setSpacing(8)
        title = QLabel("价格走势参考")
        title.setObjectName("H1")
        root.addWidget(title)
        sub = QLabel("新品市场价与本商品二手估价的近 6 个月示意，仅供参考")
        sub.setObjectName("Muted")
        root.addWidget(sub)
        summary = QLabel(f"新品市场价：¥{data.get('new_price', '—')}    "
                         f"本商品估价：¥{data.get('low', '—')} – ¥{data.get('high', '—')}")
        summary.setStyleSheet("font-size:11.5pt; font-weight:600;")
        root.addWidget(summary)
        chart = TrendChart(data.get("points") or [])
        root.addWidget(chart)
        src = "AI 模型（DeepSeek）" if data.get("source") == "ai" else "本地规则估算"
        note = QLabel(f"说明：{data.get('note', '')}（来源：{src}）")
        note.setWordWrap(True)
        note.setStyleSheet(f"color:{MUTED}; font-size:9pt;")
        root.addWidget(note)
        reason = QLabel("定价理由：" + str(data.get("reason", "")))
        reason.setWordWrap(True)
        reason.setStyleSheet(f"color:{MUTED}; font-size:9pt;")
        root.addWidget(reason)
        root.addStretch(1)
        btns = QHBoxLayout()
        btns.addStretch(1)
        close = QPushButton("关闭")
        close.clicked.connect(self.accept)
        btns.addWidget(close)
        root.addLayout(btns)
