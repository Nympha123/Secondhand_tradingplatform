"""发布商品、商品详情、AI 客服三个对话框。"""
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (QDialog, QDoubleSpinBox, QFrame, QGridLayout,
                             QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
                             QSizePolicy, QTextEdit, QVBoxLayout, QWidget)

from client.ui.tasks import TaskRunner
from client.ui.theme import CATEGORY_COLORS, MUTED, PRICE, repolish
from client.ui.widgets import (CategoryMark, ChatBubble, Combo, fmt_price, hdivider,
                               short_time)


class _BaseDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.tasks = TaskRunner(self)
        self.setModal(True)


# ---------------------------------------------------------------- 发布商品
class PublishDialog(_BaseDialog):
    def __init__(self, client, meta: dict, parent=None):
        super().__init__(parent)
        self.client = client
        self.product_id = None
        self.categories = meta.get("categories") or ["其他"]
        self.conditions = meta.get("conditions") or ["九成新"]
        self.setWindowTitle("发布商品")
        self.setFixedSize(600, 596)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(12)

        title = QLabel("发布二手商品")
        title.setObjectName("H1")
        root.addWidget(title)
        sub = QLabel("填写基本信息即可上架，描述不会写可以让 AI 代劳")
        sub.setObjectName("Muted")
        root.addWidget(sub)

        form = QGridLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)

        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("例如：《信号与系统》第三版 郑君里")
        self.title_input.setMaxLength(40)
        form.addWidget(self._label("商品名称"), 0, 0)
        form.addWidget(self.title_input, 1, 0, 1, 3)

        self.category_box = Combo()
        self.category_box.addItems(self.categories)
        self.condition_box = Combo()
        self.condition_box.addItems(self.conditions)
        self.condition_box.setCurrentText("九成新")
        self.price_box = QDoubleSpinBox()
        self.price_box.setRange(0.0, 100000.0)
        self.price_box.setDecimals(0)
        self.price_box.setSingleStep(5)
        self.price_box.setPrefix("¥ ")
        form.addWidget(self._label("分类"), 2, 0)
        form.addWidget(self._label("成色"), 2, 1)
        form.addWidget(self._label("价格"), 2, 2)
        form.addWidget(self.category_box, 3, 0)
        form.addWidget(self.condition_box, 3, 1)
        form.addWidget(self.price_box, 3, 2)

        self.tags_input = QLineEdit()
        self.tags_input.setPlaceholderText("标签，用逗号分隔，例如：考研,教材（选填）")
        form.addWidget(self._label("标签"), 4, 0)
        form.addWidget(self.tags_input, 5, 0, 1, 3)
        form.setColumnStretch(0, 2)
        form.setColumnStretch(1, 2)
        form.setColumnStretch(2, 1)
        root.addLayout(form)

        desc_head = QHBoxLayout()
        desc_head.addWidget(self._label("商品描述"))
        desc_head.addStretch(1)
        self.ai_hint = QLabel("")
        self.ai_hint.setStyleSheet(f"color:{MUTED}; font-size:8.5pt;")
        desc_head.addWidget(self.ai_hint)
        self.ai_btn = QPushButton("AI 生成描述")
        self.ai_btn.setProperty("role", "ghost")
        self.ai_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ai_btn.clicked.connect(self.generate_description)
        desc_head.addWidget(self.ai_btn)
        root.addLayout(desc_head)

        self.desc_input = QTextEdit()
        self.desc_input.setPlaceholderText("介绍成色、使用时长、配件、交易方式……")
        self.desc_input.setFixedHeight(150)
        root.addWidget(self.desc_input)

        self.error = QLabel("")
        self.error.setStyleSheet("color:#D92D20; font-size:9pt;")
        self.error.setWordWrap(True)
        root.addWidget(self.error)
        root.addStretch(1)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        self.submit = QPushButton("发布")
        self.submit.setProperty("role", "primary")
        self.submit.setFixedWidth(120)
        self.submit.setCursor(Qt.CursorShape.PointingHandCursor)
        self.submit.clicked.connect(self.do_publish)
        buttons.addWidget(cancel)
        buttons.addWidget(self.submit)
        root.addLayout(buttons)

    @staticmethod
    def _label(text: str) -> QLabel:
        label = QLabel(text)
        label.setStyleSheet(f"color:{MUTED}; font-size:9pt;")
        return label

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
        self.tasks.run(lambda: self.client.call("product.publish", **payload),
                       self._on_published, self._on_publish_error)

    def _on_published(self, data):
        self.product_id = data.get("product_id")
        self.accept()

    def _on_publish_error(self, code, message):
        self.submit.setEnabled(True)
        self.submit.setText("发布")
        self.error.setText(message)


# ---------------------------------------------------------------- 商品详情
class DetailDialog(_BaseDialog):
    changed = pyqtSignal()

    def __init__(self, client, product_id: int, parent=None):
        super().__init__(parent)
        self.client = client
        self.product_id = product_id
        self.product = None
        self.is_owner = False
        self.setWindowTitle("商品详情")
        self.setFixedSize(780, 680)
        self._build()
        self.reload()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(12)

        body = QHBoxLayout()
        body.setSpacing(18)

        # 左列
        left = QVBoxLayout()
        left.setSpacing(10)
        self.cover_holder = QWidget()
        self.cover_holder.setFixedSize(200, 200)
        cover_layout = QVBoxLayout(self.cover_holder)
        cover_layout.setContentsMargins(0, 0, 0, 0)
        self.mark = CategoryMark("其他", 200)
        cover_layout.addWidget(self.mark)
        left.addWidget(self.cover_holder)

        self.seller_panel = QFrame()
        self.seller_panel.setObjectName("Panel")
        seller_layout = QVBoxLayout(self.seller_panel)
        seller_layout.setContentsMargins(14, 12, 14, 12)
        seller_layout.setSpacing(4)
        self.seller_name = QLabel("—")
        self.seller_name.setStyleSheet("font-weight:600;")
        self.seller_meta = QLabel("")
        self.seller_meta.setStyleSheet(f"color:{MUTED}; font-size:9pt;")
        seller_layout.addWidget(QLabel("卖家"))
        seller_layout.addWidget(self.seller_name)
        seller_layout.addWidget(self.seller_meta)
        left.addWidget(self.seller_panel)

        tip = QFrame()
        tip.setObjectName("Panel")
        tip_layout = QVBoxLayout(tip)
        tip_layout.setContentsMargins(14, 12, 14, 12)
        tip_layout.setSpacing(6)
        tip_title = QLabel("交易提示")
        tip_title.setStyleSheet("font-weight:600;")
        tip_body = QLabel("建议在图书馆、食堂等人多处当面交易，验货后再付款；"
                          "不要提前转账，也不要点击陌生链接。")
        tip_body.setWordWrap(True)
        tip_body.setStyleSheet(f"color:{MUTED}; font-size:9pt;")
        tip_layout.addWidget(tip_title)
        tip_layout.addWidget(tip_body)
        left.addWidget(tip)
        left.addStretch(1)
        body.addLayout(left)

        # 右列
        right = QVBoxLayout()
        right.setSpacing(8)

        head = QHBoxLayout()
        self.title_label = QLabel("加载中…")
        self.title_label.setObjectName("H1")
        self.title_label.setWordWrap(True)
        head.addWidget(self.title_label, 1)
        self.fav_btn = QPushButton("♡ 收藏")
        self.fav_btn.setProperty("role", "ghost")
        self.fav_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.fav_btn.clicked.connect(self.toggle_favorite)
        head.addWidget(self.fav_btn, 0, Qt.AlignmentFlag.AlignTop)
        right.addLayout(head)

        price_row = QHBoxLayout()
        self.price_label = QLabel("¥ 0")
        self.price_label.setStyleSheet(f"color:{PRICE}; font-size:22pt; font-weight:700;")
        price_row.addWidget(self.price_label)
        price_row.addSpacing(10)
        self.chips = QHBoxLayout()
        self.chips.setSpacing(6)
        price_row.addLayout(self.chips)
        price_row.addStretch(1)
        self.views_label = QLabel("")
        self.views_label.setStyleSheet(f"color:{MUTED}; font-size:9pt;")
        price_row.addWidget(self.views_label)
        right.addLayout(price_row)
        right.addWidget(hdivider())

        desc_title = QLabel("商品描述")
        desc_title.setStyleSheet("font-weight:600;")
        right.addWidget(desc_title)
        self.desc_scroll = QScrollArea()
        self.desc_scroll.setWidgetResizable(True)
        self.desc_scroll.setFixedHeight(126)
        self.desc_scroll.setStyleSheet("background:transparent;")
        holder = QWidget()
        holder_layout = QVBoxLayout(holder)
        holder_layout.setContentsMargins(0, 0, 6, 0)
        self.desc_label = QLabel("")
        self.desc_label.setWordWrap(True)
        self.desc_label.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.desc_label.setStyleSheet("line-height:1.6;")
        holder_layout.addWidget(self.desc_label)
        holder_layout.addStretch(1)
        self.desc_scroll.setWidget(holder)
        right.addWidget(self.desc_scroll)

        right.addWidget(hdivider())
        msg_head = QHBoxLayout()
        msg_head.addWidget(self._section_label("留言咨询"))
        self.msg_count = QLabel("0 条")
        self.msg_count.setStyleSheet(f"color:{MUTED}; font-size:9pt;")
        msg_head.addWidget(self.msg_count)
        msg_head.addStretch(1)
        right.addLayout(msg_head)

        self.msg_scroll = QScrollArea()
        self.msg_scroll.setWidgetResizable(True)
        self.msg_scroll.setMinimumHeight(150)
        self.msg_holder = QWidget()
        self.msg_layout = QVBoxLayout(self.msg_holder)
        self.msg_layout.setContentsMargins(0, 0, 6, 0)
        self.msg_layout.setSpacing(2)
        self.msg_layout.addStretch(1)
        self.msg_scroll.setWidget(self.msg_holder)
        right.addWidget(self.msg_scroll, 1)

        row = QHBoxLayout()
        self.msg_input = QLineEdit()
        self.msg_input.setPlaceholderText("问问成色、配件、能不能便宜…")
        self.msg_input.returnPressed.connect(self.send_message)
        self.send_btn = QPushButton("发送")
        self.send_btn.setProperty("role", "primary")
        self.send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_btn.clicked.connect(self.send_message)
        row.addWidget(self.msg_input, 1)
        row.addWidget(self.send_btn)
        right.addLayout(row)
        body.addLayout(right, 1)
        root.addLayout(body)

        foot = QHBoxLayout()
        self.sentiment_hint = QLabel("")
        self.sentiment_hint.setStyleSheet(f"color:{MUTED}; font-size:9pt;")
        foot.addWidget(self.sentiment_hint)
        foot.addStretch(1)
        self.delete_btn = QPushButton("下架商品")
        self.delete_btn.setProperty("role", "danger")
        self.delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.delete_btn.clicked.connect(self.delete_product)
        self.delete_btn.hide()
        foot.addWidget(self.delete_btn)
        close = QPushButton("关闭")
        close.clicked.connect(self.accept)
        foot.addWidget(close)
        root.addLayout(foot)

    @staticmethod
    def _section_label(text):
        label = QLabel(text)
        label.setStyleSheet("font-weight:600;")
        return label

    # ------------------------------------------------------------------ 数据
    def reload(self):
        self.tasks.run(lambda: self.client.call("product.get", product_id=self.product_id),
                       self._on_loaded, self._on_error)

    def _on_loaded(self, data):
        product = data.get("product") or {}
        self.product = product
        self.setWindowTitle(product.get("title", "商品详情"))
        layout = self.cover_holder.layout()
        if layout is not None:
            layout.removeWidget(self.mark)
            self.mark.deleteLater()
        self.mark = CategoryMark(product.get("category", "其他"), 200)
        self.cover_holder.layout().addWidget(self.mark)

        self.title_label.setText(product.get("title", ""))
        self.price_label.setText(fmt_price(product.get("price")))
        self.views_label.setText(f"{product.get('views', 0)} 次浏览 · {short_time(product.get('created_at', ''))}")
        self.seller_name.setText((product.get("seller") or {}).get("nickname", "—"))
        self.seller_meta.setText(f"{product.get('category', '')} · {product.get('condition', '')}")
        self.desc_label.setText(product.get("description") or "卖家没有填写描述。")

        while self.chips.count():
            item = self.chips.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.chips.addWidget(self._chip(product.get("category", ""), soft=True))
        self.chips.addWidget(self._chip(product.get("condition", ""), soft=True))
        if product.get("status") == "on_sale":
            self.chips.addWidget(self._chip("在售", color="#12B76A"))
        else:
            self.chips.addWidget(self._chip("已下架", color="#98A2B3"))

        self.fav_btn.setText("♥ 已收藏" if product.get("favorited") else "♡ 收藏")
        self.fav_btn.setProperty("on", bool(product.get("favorited")))
        self.is_owner = bool(product.get("is_owner"))
        self.delete_btn.setVisible(self.is_owner)
        if self.is_owner:
            self.msg_input.setPlaceholderText("回复买家的留言…")
        self.load_messages()

    def _chip(self, text: str, soft=False, color=None) -> QLabel:
        if not text:
            text = "—"
        bg = color or "#EEF0FF"
        fg = "#FFFFFF" if color else "#4F46E5"
        chip = QLabel(text)
        chip.setStyleSheet(f"background:{bg}; color:{fg}; border-radius:9px;"
                           "padding:2px 9px; font-size:8.5pt;")
        chip.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        return chip

    def _on_error(self, code, message):
        self.title_label.setText("加载失败")
        self.desc_label.setText(message)

    # ------------------------------------------------------------------ 留言
    def load_messages(self):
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
            hint.setStyleSheet(f"color:{MUTED}; font-size:9pt; padding:10px 2px;")
            self.msg_layout.insertStretch(self.msg_layout.count() - 1)
            self.msg_layout.insertWidget(self.msg_layout.count() - 1, hint)
        for msg in items:
            sentiment = msg.get("sentiment") or ""
            meta = short_time(msg.get("created_at", ""))
            if sentiment:
                meta = f"{meta} · 情感：{sentiment}"
            bubble = ChatBubble(msg.get("content", ""), bool(msg.get("mine")),
                                msg.get("from_nickname", ""), meta)
            self.msg_layout.insertWidget(self.msg_layout.count() - 1, bubble)
        self._scroll_bottom(self.msg_scroll)

    def send_message(self):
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
        if not self.product:
            return
        self.fav_btn.setEnabled(False)

        def done(data):
            self.fav_btn.setEnabled(True)
            on = bool(data.get("favorited"))
            self.fav_btn.setText("♥ 已收藏" if on else "♡ 收藏")
            self.fav_btn.setProperty("on", on)
            repolish(self.fav_btn)
            self.product["favorited"] = on
            self.changed.emit()

        self.tasks.run(lambda: self.client.call("favorite.toggle", product_id=self.product_id),
                       done, lambda c, m: self.fav_btn.setEnabled(True))

    def delete_product(self):
        self.tasks.run(lambda: self.client.call("product.delete", product_id=self.product_id),
                       self._on_deleted, lambda c, m: None)

    def _on_deleted(self, data):
        self.changed.emit()
        self.accept()


# ---------------------------------------------------------------- AI 客服
class AssistantDialog(_BaseDialog):
    def __init__(self, client, product=None, parent=None):
        super().__init__(parent)
        self.client = client
        self.product = product or {}
        self.setWindowTitle("AI 客服")
        self.setFixedSize(460, 620)
        self._build()
        greeting = ("你好，我是校园易物的 AI 助手。交易流程、商品情况、售后规则都可以问我～")
        if self.product.get("title"):
            greeting = (f"你好，我是校园易物的 AI 助手。关于「{self.product['title']}」"
                        "或交易流程，有什么想问的？")
        self._add_bubble(greeting, mine=False, name="AI 助手")

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        head = QHBoxLayout()
        avatar = QLabel("AI")
        avatar.setFixedSize(36, 36)
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar.setStyleSheet("background:#EEF0FF; color:#4F46E5; border-radius:10px; font-size:14pt;")
        head.addWidget(avatar)
        head_text = QVBoxLayout()
        head_text.setSpacing(1)
        name = QLabel("AI 客服")
        name.setStyleSheet("font-weight:600; font-size:11pt;")
        self.source_label = QLabel("本地知识库兜底")
        self.source_label.setStyleSheet(f"color:{MUTED}; font-size:8.5pt;")
        head_text.addWidget(name)
        head_text.addWidget(self.source_label)
        head.addLayout(head_text)
        head.addStretch(1)
        root.addLayout(head)
        root.addWidget(hdivider())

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
        for text in ("怎么当面交易？", "价格能便宜吗？", "可以退货吗？"):
            btn = QPushButton(text)
            btn.setProperty("role", "chip")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, q=text: self.ask(q))
            quick.addWidget(btn)
        quick.addStretch(1)
        root.addLayout(quick)

        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("输入你的问题…")
        self.input.returnPressed.connect(lambda: self.ask(self.input.text().strip()))
        self.send_btn = QPushButton("发送")
        self.send_btn.setProperty("role", "primary")
        self.send_btn.setFixedWidth(76)
        self.send_btn.clicked.connect(lambda: self.ask(self.input.text().strip()))
        row.addWidget(self.input, 1)
        row.addWidget(self.send_btn)
        root.addLayout(row)

    def ask(self, question: str):
        question = (question or "").strip()
        if not question:
            return
        self.input.clear()
        self._add_bubble(question, mine=True)
        self.send_btn.setEnabled(False)
        self.send_btn.setText("…")
        payload = {"question": question}
        if self.product.get("id"):
            payload["product_id"] = self.product["id"]
        self.tasks.run(lambda: self.client.call("ai.chat", **payload),
                       self._on_answer, self._on_error)

    def _on_answer(self, data):
        self.send_btn.setEnabled(True)
        self.send_btn.setText("发送")
        self.source_label.setText("来自大模型" if data.get("source") == "ai" else "本地知识库兜底")
        self._add_bubble(data.get("answer", ""), mine=False, name="AI 助手")

    def _on_error(self, code, message):
        self.send_btn.setEnabled(True)
        self.send_btn.setText("发送")
        self._add_bubble(message, mine=False, name="AI 助手")

    def _add_bubble(self, text, mine, name=""):
        bubble = ChatBubble(text, mine, name)
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, bubble)
        QTimer.singleShot(0, lambda: self.scroll.verticalScrollBar().setValue(
            self.scroll.verticalScrollBar().maximum()))
