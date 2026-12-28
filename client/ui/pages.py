"""主窗口内的页面：首页、收藏、我的发布、个人中心、设置。"""
import base64

from PyQt6.QtCore import Qt, QSize, QPoint, QRectF, QBuffer, QByteArray, QIODevice, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QIcon, QPainter, QPainterPath, QPixmap
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QDialog, QFileDialog, QFrame, QGridLayout,
                             QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
                             QScrollArea, QSizePolicy, QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

from client.ui import theme
from client.ui.tasks import TaskRunner
from client.ui.theme import ACCENT, DANGER, MUTED, SUCCESS
from client.ui.visual import (ActionButton, DotField, SectionTitle, FavoriteOrbit,
                                MyProductsOrbit, MessagesOrbit, SearchOrbit, TradesOrbit, symbol)
from client.ui.widgets import (Combo, EmptyState, ProductGrid, crop_cover, decode_pixmap,
                               fmt_price, hdivider, short_time)
from config import DATA_DIR, load_config, save_config


class _AvatarLabel(QLabel):
    """可点击的个人中心头像（点击后选择本地图片上传）。"""
    clicked = pyqtSignal()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


def _rounded_avatar(pix: QPixmap, size: int = 72, radius: int = 20) -> QPixmap:
    scaled = crop_cover(pix, size, size)
    out = QPixmap(size, size)
    out.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, size, size), radius, radius)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, scaled)
    painter.end()
    return out


class ResultArea(QWidget):
    """网格 / 空状态 / 加载提示三态切换。"""

    product_clicked = pyqtSignal(int)
    favorite_clicked = pyqtSignal(int, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack)

        self.grid = ProductGrid()
        self.grid.product_clicked.connect(self.product_clicked)
        self.grid.favorite_clicked.connect(self.favorite_clicked)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(self.grid)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.stack.addWidget(self.scroll)

        self.empty = EmptyState(art_factory=None)
        self.stack.addWidget(self.empty)

        self.loading = QLabel("正在加载…")
        self.loading.setStyleSheet("font-weight:600; color:#434B4F;")
        self.loading.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.stack.addWidget(self.loading)

    def show_loading(self):
        self.stack.setCurrentWidget(self.loading)

    def show_items(self, items, empty_title="这里还什么都没有", hint="换个分类或关键词试试",
                   *, empty_art=None):
        if not items:
            self.stack.removeWidget(self.empty)
            self.empty.deleteLater()
            self.empty = EmptyState(empty_title, hint, art_factory=empty_art)
            self.stack.addWidget(self.empty)
            self.stack.setCurrentWidget(self.empty)
            self.grid.set_products([])
            return
        self.grid.set_products(items)
        self.stack.setCurrentWidget(self.scroll)


class FilterDialog(QDialog):
    """首页排序与筛选弹层：分类 + 排序（已去掉成色/价格输入与标题行）。"""

    CATEGORIES = ["全部", "教材书籍", "数码电子", "生活用品", "运动器材", "服饰鞋包", "乐器文娱", "其他"]
    SORTS = [("最新发布", "new"), ("价格从低到高", "price_asc"),
             ("价格从高到低", "price_desc"), ("浏览最多", "views_desc")]

    def __init__(self, home):
        super().__init__(home)
        self.home = home
        self.setWindowTitle("推荐好物")
        self.setModal(True)
        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setFixedWidth(300)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        # 整个下拉内容放进白色方框容器（白底 + 细边），不再露出点线背景
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        card = QFrame()
        card.setObjectName("FilterCard")
        card.setStyleSheet(
            "#FilterCard {background:#FFFFFF;border:1px solid #E1E5E1;border-radius:4px;}")
        outer.addWidget(card)
        root = QVBoxLayout(card)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(10)

        title = QLabel("推荐好物")
        title.setStyleSheet("font-weight:700; font-size:12pt; color:#181B1D;")
        root.addWidget(title)

        # 分类：每行 3 个 chip（8 个选项排成 3/3/2）
        grid = QGridLayout()
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(6)
        self.chip_group = QButtonGroup(self)
        self.chip_group.setExclusive(True)
        for i, name in enumerate(self.CATEGORIES):
            chip = QPushButton(name)
            chip.setProperty("role", "chip")
            chip.setCheckable(True)
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            self.chip_group.addButton(chip)
            grid.addWidget(chip, i // 3, i % 3)
        root.addLayout(grid)

        # 排序（去掉「排序」标题），放在原成色/价格所在的分类下方
        self.sort_box = Combo()
        for label, value in self.SORTS:
            self.sort_box.addItem(label, value)
        self.sort_box.setFixedWidth(170)
        root.addWidget(self.sort_box, 0, Qt.AlignmentFlag.AlignLeft)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.apply_btn = ActionButton("应用")
        self.apply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.apply_btn.clicked.connect(self._apply_clicked)
        buttons.addWidget(self.apply_btn)
        root.addLayout(buttons)

    def show_dropdown(self, anchor):
        """在首页三横线按钮正下方弹出（右边缘对齐按钮右边缘），点击外部自动关闭。"""
        self.adjustSize()
        pos = anchor.mapToGlobal(QPoint(0, anchor.height() + 6))
        x = pos.x() + anchor.width() - self.width()
        screen_geo = anchor.screen().availableGeometry()
        x = max(screen_geo.left() + 4, min(x, screen_geo.right() - self.width() - 4))
        y = pos.y()
        if y + self.height() > screen_geo.bottom():
            y = anchor.mapToGlobal(QPoint(0, 0)).y() - self.height() - 6
        self.move(x, max(y, screen_geo.top() + 4))
        self.show()
        self.raise_()

    def sync_from_home(self):
        sort_idx = self.sort_box.findData(self.home.sort)
        self.sort_box.setCurrentIndex(sort_idx if sort_idx >= 0 else 0)
        for btn in self.chip_group.buttons():
            btn.setChecked(btn.text() == self.home.category)

    def _apply_clicked(self):
        self.home._apply_filters()
        self.accept()


class HomePage(QWidget):
    product_clicked = pyqtSignal(int)
    favorite_clicked = pyqtSignal(int, bool)

    def __init__(self, client, parent=None):
        super().__init__(parent)
        self.client = client
        self.tasks = TaskRunner(self)
        self.category = "全部"
        self.sort = "new"
        self.keyword = ""
        self.semantic = False
        self.filter_dialog = FilterDialog(self)
        # 测试/旧代码兼容的别名：筛选控件现在都在弹层里
        self.chip_group = self.filter_dialog.chip_group
        self.sort_box = self.filter_dialog.sort_box
        self.apply_filter_btn = self.filter_dialog.apply_btn
        self._build()
        self.reload()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        head = QHBoxLayout()
        self.title = SectionTitle("校园好物")
        head.addWidget(self.title)
        self.subtitle = QLabel("")
        self.subtitle.setObjectName("Muted")
        self.subtitle.setWordWrap(True)
        head.addSpacing(8)
        head.addWidget(self.subtitle)
        head.addStretch(1)
        # 刷新当前搜索结果（放在排序筛选图标左侧）
        self.refresh_btn = QPushButton()
        self.refresh_btn.setObjectName("RefreshButton")
        self.refresh_btn.setFixedSize(42, 38)
        self.refresh_btn.setIcon(QIcon(symbol("刷新", 24)))
        self.refresh_btn.setIconSize(QSize(24, 24))
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.setToolTip("刷新")
        self.refresh_btn.setAccessibleName("刷新")
        self.refresh_btn.setStyleSheet(
            "QPushButton {background:transparent;border:none;padding:0;}"
            "QPushButton:hover {background:#ECEFEA;border:none;border-radius:5px;}"
            "QPushButton:pressed {background:#E2E5E1;border:none;border-radius:5px;}")
        self.refresh_btn.clicked.connect(self.reload)
        head.addWidget(self.refresh_btn)
        head.addSpacing(4)
        # 排序与筛选合并为一个三横线图标入口（点击打开同一个弹层）
        self.sort_filter_btn = QPushButton()
        self.sort_filter_btn.setObjectName("SortFilterButton")
        self.sort_filter_btn.setFixedSize(42, 38)
        # 与其它图标一致的线框风格：透明底、深色细三横线，不使用深色色块/白字
        self.sort_filter_btn.setIcon(QIcon(symbol("排序筛选", 24)))
        self.sort_filter_btn.setIconSize(QSize(24, 24))
        self.sort_filter_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sort_filter_btn.setToolTip("排序与筛选")
        self.sort_filter_btn.setAccessibleName("排序与筛选")
        self.sort_filter_btn.setStyleSheet(
            "QPushButton {background:transparent;border:none;padding:0;}"
            "QPushButton:hover {background:#ECEFEA;border:none;border-radius:5px;}"
            "QPushButton:pressed {background:#E2E5E1;border:none;border-radius:5px;}")
        self.sort_filter_btn.clicked.connect(self._open_filters)
        head.addWidget(self.sort_filter_btn)
        root.addLayout(head)

        # 语义搜索结果说明单独占一整行，做成自适应宽度的提示框（不再挤在标题右侧）
        self.semantic_box = QFrame()
        self.semantic_box.setObjectName("AIInsightBox")
        self.semantic_box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        insight_layout = QVBoxLayout(self.semantic_box)
        insight_layout.setContentsMargins(16, 11, 16, 11)
        insight_layout.setSpacing(0)
        self.semantic_label = QLabel("")
        self.semantic_label.setObjectName("AIInsightLabel")
        self.semantic_label.setWordWrap(True)
        self.semantic_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        insight_layout.addWidget(self.semantic_label)
        self.semantic_box.hide()
        root.addWidget(self.semantic_box)


        self.result = ResultArea()
        self.result.product_clicked.connect(self.product_clicked)
        self.result.favorite_clicked.connect(self.favorite_clicked)
        root.addWidget(self.result, 1)

    # ------------------------------------------------------------------
    def _on_category(self, name):
        self.category = name
        for btn in self.chip_group.buttons():
            btn.setChecked(btn.text() == name)
        self.semantic = False
        self.reload()

    def _open_filters(self):
        self.filter_dialog.sync_from_home()
        self.filter_dialog.show_dropdown(self.sort_filter_btn)

    def _update_filter_label(self):
        active = 1 if self.category != "全部" else 0
        self.sort_filter_btn.setToolTip(
            f"排序与筛选 · 已筛选分类" if active else "排序与筛选")

    def _on_sort(self):
        self.sort = self.sort_box.currentData()
        self.reload()

    def apply_search(self, keyword: str, semantic: bool = False):
        self.keyword = keyword.strip()
        self.semantic = semantic and bool(self.keyword)
        # 搜索默认在全部商品里找，避免残留的分类把结果过滤成空
        self.category = "全部"
        for btn in self.chip_group.buttons():
            btn.setChecked(btn.text() == "全部")
        self.reload()

    def reset(self):
        self.keyword = ""
        self.semantic = False
        self.category = "全部"
        for btn in self.chip_group.buttons():
            btn.setChecked(btn.text() == "全部")
        self.reload()

    def _apply_filters(self):
        checked = self.chip_group.checkedButton()
        self.category = checked.text() if checked else "全部"
        sort_value = self.sort_box.currentData()
        if sort_value:
            self.sort = sort_value
        self.semantic = False
        self.reload()
        return True

    def _clear_filters(self):
        self.category = "全部"
        for btn in self.chip_group.buttons():
            btn.setChecked(btn.text() == "全部")
        self.reload()

    def reload(self):
        self._update_filter_label()
        self.result.show_loading()
        self.subtitle.setText("")
        self.semantic_box.hide()
        if self.semantic:
            self.title.setText("语义搜索")
            self.semantic_label.setText(f"“{self.keyword}”—— 正在理解需求…")
            self.semantic_box.show()
            self.tasks.run(lambda: self.client.call("search.semantic", query=self.keyword),
                           self._on_semantic, self._on_error)
            return
        self.title.setText("校园好物" if not self.keyword else "搜索结果")
        if self.keyword:
            self.subtitle.setText(f"关键词：{self.keyword}")
        params = {"category": self.category, "keyword": self.keyword, "sort": self.sort}
        self.tasks.run(lambda: self.client.call("product.list", **params),
                       self._on_list, self._on_error)

    def _on_list(self, data):
        items = data.get("items") or []
        total = data.get("total", len(items))
        if self.keyword or self.category != "全部":
            self.subtitle.setText(f"{total} 件商品")
        else:
            self.subtitle.setText(f"在售 {total} 件")
        self.result.show_items(items, "没有找到相关商品", "换个关键词，或看看其他分类",
                               empty_art=SearchOrbit)
        self.set_products_hint(total)

    def set_products_hint(self, total):
        if total == 0:
            return

    def _on_semantic(self, data):
        items = data.get("items") or []
        source = "AI 重排" if data.get("source") == "ai" else "关键词匹配"
        intent = data.get("intent") or {}
        bits = []
        kw = intent.get("keywords") or self.keyword
        bits.append(f"「{kw}」")
        if intent.get("category"):
            bits.append(str(intent["category"]))
        if intent.get("condition"):
            bits.append(str(intent["condition"]))
        if intent.get("min_price") is not None:
            bits.append(f"≥¥{float(intent['min_price']):g}")
        if intent.get("max_price") is not None:
            bits.append(f"≤¥{float(intent['max_price']):g}")
        self.semantic_label.setText(f"{len(items)} 条 · {source} · 理解为：" + " ".join(bits))
        self.semantic_box.show()
        self.result.show_items(items, "没有理解你的需求", "试着描述得更具体一些，例如“300 以内九成新的耳机”",
                               empty_art=SearchOrbit)

    def _on_error(self, code, message):
        if self.semantic:
            self.semantic_label.setText(message)
            self.semantic_box.show()
        else:
            self.subtitle.setText(message)
        self.result.show_items([], "加载失败", message)


class FavoritesPage(QWidget):
    product_clicked = pyqtSignal(int)
    favorite_clicked = pyqtSignal(int, bool)

    def __init__(self, client, parent=None):
        super().__init__(parent)
        self.client = client
        self.tasks = TaskRunner(self)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)
        head = QHBoxLayout()
        title = SectionTitle("我的收藏")
        head.addWidget(title)
        self.count = QLabel("")
        self.count.setObjectName("Muted")
        head.addSpacing(8)
        head.addWidget(self.count)
        head.addStretch(1)
        root.addLayout(head)
        self.result = ResultArea()
        self.result.product_clicked.connect(self.product_clicked)
        self.result.favorite_clicked.connect(self.favorite_clicked)
        root.addWidget(self.result, 1)

    def reload(self):
        self.result.show_loading()
        self.tasks.run(lambda: self.client.call("favorite.list"),
                       self._on_list, self._on_error)

    def _on_list(self, data):
        items = data.get("items") or []
        self.count.setText(f"{len(items)} 件")
        self.result.show_items(items, "还没有收藏任何商品", "点击商品卡片右上角的爱心即可收藏",
                               empty_art=FavoriteOrbit)

    def _on_error(self, code, message):
        self.result.show_items([], "加载失败", message, empty_art=None)


class MyProductsPage(QWidget):
    product_clicked = pyqtSignal(int)
    publish_requested = pyqtSignal()

    def __init__(self, client, parent=None):
        super().__init__(parent)
        self.client = client
        self.tasks = TaskRunner(self)
        self._all_items = []
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)
        head = QHBoxLayout()
        title = SectionTitle("我的发布")
        head.addWidget(title)
        self.count = QLabel("")
        self.count.setObjectName("Muted")
        head.addSpacing(8)
        head.addWidget(self.count)
        head.addStretch(1)
        self.status_filter = Combo()
        self.status_filter.addItem("全部状态", "all")
        self.status_filter.addItem("在售", "on_sale")
        self.status_filter.addItem("已预订", "reserved")
        self.status_filter.addItem("已售出", "sold")
        self.status_filter.setFixedWidth(134)  # 保证「全部状态」四字 + 箭头能完整显示
        self.status_filter.currentIndexChanged.connect(lambda _i: self._render())
        head.addWidget(self.status_filter)
        publish = ActionButton("＋ 发布新商品")
        publish.setCursor(Qt.CursorShape.PointingHandCursor)
        publish.clicked.connect(self.publish_requested)
        head.addWidget(publish)
        root.addLayout(head)

        self.list_widget = QWidget()
        self.list_layout = QVBoxLayout(self.list_widget)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(10)
        self.list_layout.addStretch(1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(self.list_widget)
        root.addWidget(self.scroll, 1)

        self.empty = EmptyState("还没有发布过商品", "点右上角「发布新商品」开始吧",
                                art_factory=MyProductsOrbit)
        root.addWidget(self.empty, 1)
        self.empty.hide()

    def reload(self):
        self.count.setText("正在加载…")
        self.tasks.run(lambda: self.client.call("product.mine"),
                       self._on_list, lambda c, m: self.count.setText("加载失败 · " + m))

    def _on_list(self, data):
        self._all_items = data.get("items") or []
        self._render()

    def _render(self):
        wanted = self.status_filter.currentData() or "all"
        items = [p for p in self._all_items if wanted == "all" or p.get("status") == wanted]
        self.count.setText(f"{len(items)} 件")
        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.empty.setVisible(not items)
        self.scroll.setVisible(bool(items))
        for product in items:
            self.list_layout.insertWidget(self.list_layout.count() - 1, self._row(product))

    def _row(self, product) -> QWidget:
        row = QFrame()
        row.setObjectName("Panel")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(14)

        title = QLabel(product.get("title", ""))
        title.setStyleSheet("font-weight:600; font-size:10.5pt;")
        layout.addWidget(title, 1)

        status = product.get("status_text") or {"on_sale": "在售", "reserved": "已预订",
                                                 "sold": "已售出"}.get(product.get("status"), "已下架")
        sb, sf = {"在售": ("#EAFBF1", "#12613C"), "已预订": ("#FFF4E5", "#864006"),
                  "已售出": ("#E9EDE9", "#535B60")}.get(status, ("#E9EDE9", "#535B60"))
        chip = QLabel(status)
        chip.setStyleSheet(f"background:{sb}; color:{sf}; border-radius:3px;"
                           "padding:2px 9px; font-size:10pt;")
        layout.addWidget(chip)

        price = QLabel(fmt_price(product.get("price")))
        price.setObjectName("PriceSmall")
        price.setFixedWidth(90)
        price.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(price)

        meta = QLabel(f"{product.get('views', 0)} 浏览 · {short_time(product.get('created_at', ''))}")
        meta.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        meta.setFixedWidth(170)
        layout.addWidget(meta)

        view = QPushButton("查看")
        view.setProperty("role", "ghost")
        view.setCursor(Qt.CursorShape.PointingHandCursor)
        view.clicked.connect(lambda _, pid=product["id"]: self.product_clicked.emit(int(pid)))
        layout.addWidget(view)

        delete = QPushButton("下架")
        delete.setProperty("role", "danger")
        delete.setCursor(Qt.CursorShape.PointingHandCursor)
        delete.clicked.connect(
            lambda _, pid=product["id"], t=product.get("title", ""): self._delete(int(pid), t))
        layout.addWidget(delete)
        return row

    def _delete(self, product_id, title=""):
        answer = QMessageBox.question(
            self, "确认下架",
            f"确定要下架「{title}」吗？\n下架后买家将看不到该商品，且无法恢复。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.tasks.run(lambda: self.client.call("product.delete", product_id=product_id),
                       lambda _: self.reload(), lambda c, m: None)


class RecentRow(QWidget):
    """个人中心的一行商品摘要，点击打开详情。"""

    clicked = pyqtSignal(int)

    def __init__(self, product, parent=None):
        super().__init__(parent)
        self.product_id = int(product.get("id", 0))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setProperty("openable", True)
        self.setAccessibleName(product.get("title",""))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(10)

        title = QLabel(product.get("title", ""))
        title.setStyleSheet("font-size:10pt;")
        layout.addWidget(title, 1)
        price = QLabel(fmt_price(product.get("price")))
        price.setObjectName("PriceSmall")
        price.setFixedWidth(86)
        price.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(price)
        meta = QLabel(f"{product.get('views', 0)} 浏览 · {short_time(product.get('created_at', ''))}")
        meta.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        meta.setFixedWidth(170)
        layout.addWidget(meta)
        on_sale = product.get("status") == "on_sale"
        chip = QLabel("在售" if on_sale else "已下架")
        chip.setStyleSheet(
            "background:#EAFBF1; color:#12613C; border-radius:3px; padding:2px 9px; font-size:10pt;"
            if on_sale else
            "background:#E9EDE9; color:#535B60; border-radius:3px; padding:2px 9px; font-size:10pt;")
        layout.addWidget(chip)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit(self.product_id)
        else:
            super().keyPressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.product_id)
        super().mouseReleaseEvent(event)


class ProfilePage(QWidget):
    product_clicked = pyqtSignal(int)
    show_all_requested = pyqtSignal()

    def __init__(self, client, parent=None):
        super().__init__(parent)
        self.client = client
        self.tasks = TaskRunner(self)
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)
        title = SectionTitle("账号与隐私")
        root.addWidget(title)

        card = QFrame()
        card.setObjectName("Panel")
        card_layout = QHBoxLayout(card)
        card_layout.setContentsMargins(24, 20, 24, 20)
        card_layout.setSpacing(20)

        self.avatar = _AvatarLabel("?")
        self.avatar.setFixedSize(72, 72)
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.avatar.setStyleSheet("background:#181B1D; color:#FFFFFF; border-radius:20px;"
                                  "font-size:24pt; font-weight:700;")
        self.avatar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.avatar.setToolTip("点击更换头像")
        self.avatar.setAccessibleName("个人头像，点击更换")
        self.avatar.clicked.connect(self.choose_avatar)
        card_layout.addWidget(self.avatar)

        info = QVBoxLayout()
        info.setSpacing(4)
        self.nickname = QLabel("—")
        self.nickname.setStyleSheet("font-size:15pt; font-weight:700;")
        self.username = QLabel("")
        self.username.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        info.addWidget(self.nickname)
        info.addWidget(self.username)
        card_layout.addLayout(info)
        card_layout.addStretch(1)

        self.stats_layout = QHBoxLayout()
        self.stats_layout.setSpacing(28)
        card_layout.addLayout(self.stats_layout)
        root.addWidget(card)

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(16)

        pwd_card = QFrame()
        pwd_card.setObjectName("Panel")
        pwd_layout = QVBoxLayout(pwd_card)
        pwd_layout.setContentsMargins(22, 18, 22, 18)
        pwd_layout.setSpacing(10)
        pwd_title = QLabel("修改密码")
        pwd_title.setObjectName("H2")
        pwd_layout.addWidget(pwd_title)
        self.old_pwd = QLineEdit()
        self.old_pwd.setPlaceholderText("原密码")
        self.old_pwd.setEchoMode(QLineEdit.EchoMode.Password)
        self.new_pwd = QLineEdit()
        self.new_pwd.setPlaceholderText("新密码")
        self.new_pwd.setEchoMode(QLineEdit.EchoMode.Password)
        self.new_pwd2 = QLineEdit()
        self.new_pwd2.setPlaceholderText("确认新密码")
        self.new_pwd2.setEchoMode(QLineEdit.EchoMode.Password)
        for f in (self.old_pwd, self.new_pwd, self.new_pwd2):
            f.setMinimumHeight(36)
            pwd_layout.addWidget(f)
        self.pwd_msg = QLabel("")
        self.pwd_msg.setStyleSheet("font-size:10pt; color:#535B60;")
        pwd_layout.addWidget(self.pwd_msg)
        save = ActionButton("保存修改")
        save.setCursor(Qt.CursorShape.PointingHandCursor)
        save.clicked.connect(self.change_password)
        pwd_layout.addWidget(save)
        pwd_layout.addStretch(1)
        grid.addWidget(pwd_card, 0, 0, 1, 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        root.addLayout(grid)

        recent = QFrame()
        recent.setObjectName("Panel")
        recent_layout = QVBoxLayout(recent)
        recent_layout.setContentsMargins(22, 18, 22, 18)
        recent_layout.setSpacing(8)
        head = QHBoxLayout()
        recent_title = QLabel("最近发布")
        recent_title.setObjectName("H2")
        head.addWidget(recent_title)
        head.addStretch(1)
        more = QPushButton("查看全部")
        more.setProperty("role", "link")
        more.setCursor(Qt.CursorShape.PointingHandCursor)
        more.clicked.connect(self.show_all_requested)
        head.addWidget(more)
        recent_layout.addLayout(head)
        self.recent_layout = QVBoxLayout()
        self.recent_layout.setSpacing(6)
        recent_layout.addLayout(self.recent_layout)
        root.addWidget(recent)

        root.addStretch(1)

    def refresh(self, user, stats, ai_ready):
        initial = (user.get("nickname") or user.get("username") or "?")[0]
        self._avatar_initial = initial
        self._apply_avatar(user.get("avatar") or "", initial)
        self.load_recent()
        self.nickname.setText(user.get("nickname", ""))
        self.username.setText(f"@{user.get('username', '')} · 注册于 {short_time(user.get('created_at', ''))}")
        while self.stats_layout.count():
            item = self.stats_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for label, value in (("发布", stats.get("products", 0)),
                             ("收藏", stats.get("favorites", 0)),
                             ("收到留言", stats.get("messages", 0)),
                             ("信誉", stats.get("credit", "—")),
                             ("硬币", stats.get("coins", "—"))):
            box = QVBoxLayout()
            box.setSpacing(0)
            num = QLabel(str(value))
            num.setStyleSheet("font-size:18pt; font-weight:700;"
                              + (" color:#9A6A00;" if label == "硬币" else ""))
            num.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cap = QLabel(label)
            cap.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
            cap.setAlignment(Qt.AlignmentFlag.AlignCenter)
            box.addWidget(num)
            box.addWidget(cap)
            holder = QWidget()
            holder.setLayout(box)
            if label == "硬币":
                holder.setToolTip("虚拟硬币，可用于购买商品")
            self.stats_layout.addWidget(holder)

    def _apply_avatar(self, avatar_b64, initial):
        pix = decode_pixmap(avatar_b64 or "")
        if pix is not None and not pix.isNull():
            self.avatar.setPixmap(_rounded_avatar(pix, 72, 20))
        else:
            self.avatar.clear()
            self.avatar.setText(initial or "?")

    def choose_avatar(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择头像图片", "", "图片文件 (*.png *.jpg *.jpeg *.bmp *.webp)")
        if not path:
            return
        pix = QPixmap(path)
        if pix.isNull():
            QMessageBox.warning(self, "头像", "无法读取这张图片，请换一张")
            return
        square = crop_cover(pix, 256, 256)
        raw = QByteArray()
        buffer = QBuffer(raw)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        ok = square.save(buffer, "JPG", 88)
        buffer.close()
        if not ok:
            QMessageBox.warning(self, "头像", "图片处理失败，请换一张")
            return
        avatar_b64 = base64.b64encode(bytes(raw)).decode("ascii")
        self.avatar.setEnabled(False)
        self.avatar.setToolTip("正在上传头像…")
        self.tasks.run(lambda: self.client.call("auth.set_avatar", avatar=avatar_b64),
                       self._on_avatar_saved, self._on_avatar_error)

    def _on_avatar_saved(self, data):
        self.avatar.setEnabled(True)
        self.avatar.setToolTip("点击更换头像")
        avatar_b64 = data.get("avatar") or ""
        if isinstance(self.client.user, dict):
            self.client.user["avatar"] = avatar_b64
        self._apply_avatar(avatar_b64, getattr(self, "_avatar_initial", "?"))

    def _on_avatar_error(self, code, message):
        self.avatar.setEnabled(True)
        self.avatar.setToolTip("点击更换头像")
        QMessageBox.warning(self, "头像上传失败", message)

    def change_password(self):
        old, new, confirm = self.old_pwd.text(), self.new_pwd.text(), self.new_pwd2.text()
        if not old or not new:
            self.pwd_msg.setText("请填写原密码和新密码")
            return
        if new != confirm:
            self.pwd_msg.setText("两次输入的新密码不一致")
            return
        self.pwd_msg.setText("保存中…")
        self.tasks.run(
            lambda: self.client.call("auth.change_password", old_password=old, new_password=new),
            self._on_changed, self._on_error)

    def _on_changed(self, data):
        self.pwd_msg.setText("密码已更新")
        for f in (self.old_pwd, self.new_pwd, self.new_pwd2):
            f.clear()

    def _on_error(self, code, message):
        self.pwd_msg.setText(message)

    # ---------------------------------------------------------------- 最近发布
    def load_recent(self):
        self.tasks.run(lambda: self.client.call("product.mine"),
                       self._on_recent, lambda c, m: None)

    def _on_recent(self, data):
        items = (data.get("items") or [])[:4]
        while self.recent_layout.count():
            item = self.recent_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not items:
            empty = QLabel("还没有发布商品，点右上角「＋ 发布商品」试试")
            empty.setStyleSheet(f"color:{MUTED}; font-size:10pt; padding:8px 0;")
            self.recent_layout.addWidget(empty)
            return
        for product in items:
            row = RecentRow(product)
            row.clicked.connect(self.product_clicked)
            self.recent_layout.addWidget(row)



class _ClickFrame(QFrame):
    clicked = pyqtSignal(int)

    def __init__(self, pid, parent=None):
        super().__init__(parent)
        self._pid = int(pid)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setProperty("openable", True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit(self._pid)
        else:
            super().keyPressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._pid)
        super().mouseReleaseEvent(event)


class MessagesPage(QWidget):
    """我的消息：按商品聚合的会话列表，弹开后自动已读。"""

    product_clicked = pyqtSignal(int)

    def __init__(self, client, parent=None):
        super().__init__(parent)
        self.client = client
        self.tasks = TaskRunner(self)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        head = QHBoxLayout()
        title = SectionTitle("我的消息")
        head.addWidget(title)
        self.count = QLabel("")
        self.count.setObjectName("Muted")
        head.addSpacing(8)
        head.addWidget(self.count)
        head.addStretch(1)
        root.addLayout(head)

        self.list_widget = QWidget()
        self.list_layout = QVBoxLayout(self.list_widget)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(10)
        self.list_layout.addStretch(1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(self.list_widget)
        root.addWidget(self.scroll, 1)

        self.empty = EmptyState("还没有消息", "在商品详情页给卖家留个言，对方回复后会出现在这里",
                                art_factory=MessagesOrbit)
        root.addWidget(self.empty, 1)
        self.empty.hide()

    def reload(self):
        self.count.setText("正在加载…")
        self.tasks.run(lambda: self.client.call("message.inbox"),
                       self._on_list, lambda c, m: self.count.setText("加载失败 · " + m))

    def _on_list(self, data):
        items = data.get("items") or []
        unread = int(data.get("unread") or 0)
        self.count.setText(f"{len(items)} 个会话 · {unread} 条未读" if unread else f"{len(items)} 个会话")
        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.empty.setVisible(not items)
        self.scroll.setVisible(bool(items))
        for conv in items:
            self.list_layout.insertWidget(self.list_layout.count() - 1, self._row(conv))

    def _row(self, conv: dict) -> QWidget:
        row = _ClickFrame(conv.get("product_id", 0))
        row.setAccessibleName(conv.get("title") or "会话")
        row.setObjectName("Panel")
        row.clicked.connect(self.product_clicked.emit)
        layout = QHBoxLayout(row)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        title = QLabel(conv.get("title", "（商品已删除）"))
        title.setStyleSheet("font-weight:600; font-size:10.5pt;")
        layout.addWidget(title, 1)

        last = conv.get("last_content", "")
        if len(last) > 34:
            last = last[:34] + "…"
        prefix = "我：" if conv.get("last_is_mine") else f"{conv.get('last_from', '')}："
        snip = QLabel(prefix + last)
        snip.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        snip.setFixedWidth(330)
        layout.addWidget(snip)

        time = QLabel(short_time(conv.get("last_time", "")))
        time.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        time.setFixedWidth(100)
        layout.addWidget(time)

        if conv.get("unread"):
            badge = QLabel(f"{conv['unread']} 未读")
            badge.setStyleSheet("background:#AA2630; color:white; border-radius:3px;"
                                "padding:2px 8px; font-size:10pt;")
            layout.addWidget(badge)
        else:
            badge = QLabel("已读")
            badge.setStyleSheet("background:#E9EDE9; color:#535B60; border-radius:3px;"
                                "padding:2px 8px; font-size:10pt;")
            layout.addWidget(badge)

        view = QPushButton("查看")
        view.setProperty("role", "ghost")
        view.clicked.connect(lambda _, pid=conv["product_id"]: self.product_clicked.emit(int(pid)))
        layout.addWidget(view)
        return row


class StarRating(QWidget):
    """五星评分控件：可点击打分；评分后设为只读展示。"""

    rated = pyqtSignal(int)

    def __init__(self, value=0, enabled=True, parent=None):
        super().__init__(parent)
        self._value = max(0, min(5, int(value or 0)))
        self._enabled = bool(enabled)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(1)
        self.buttons = []
        for score in range(1, 6):
            btn = QPushButton("★")
            btn.setFixedSize(25, 25)
            btn.setAccessibleName(f"评 {score} 星")
            btn.clicked.connect(lambda _checked=False, s=score: self._choose(s))
            row.addWidget(btn)
            self.buttons.append(btn)
        self._refresh()

    def _refresh(self):
        for i, btn in enumerate(self.buttons, 1):
            color = "#F0B400" if i <= self._value else "#C9CEC9"
            btn.setStyleSheet(
                "QPushButton {background:transparent;border:none;padding:0 1px;"
                f"font-size:17pt;font-weight:700;color:{color};}}"
                "QPushButton:hover {color:#F0B400;}"
                "QPushButton:disabled {background:transparent;border:none;}")
            btn.setEnabled(self._enabled)
            btn.setCursor(Qt.CursorShape.PointingHandCursor if self._enabled
                          else Qt.CursorShape.ArrowCursor)
            btn.setToolTip(f"给这次交易打 {i} 星" if self._enabled else "")

    def _choose(self, score):
        if not self._enabled:
            return
        self._value = score
        self._enabled = False
        self._refresh()
        self.rated.emit(score)

    def set_value(self, value, enabled=False):
        self._value = max(0, min(5, int(value or 0)))
        self._enabled = bool(enabled)
        self._refresh()


class TradesPage(QWidget):
    """交易历史：我买到的 / 我卖出的，五星评分会计入对方信誉值。"""

    rating_changed = pyqtSignal()

    def __init__(self, client, parent=None):
        super().__init__(parent)
        self.client = client
        self.tasks = TaskRunner(self)
        self._mode = "buy"
        self._all_items = []
        self.rating_widgets = {}
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        head = QHBoxLayout()
        head.addWidget(SectionTitle("交易历史"))
        self.count = QLabel("")
        self.count.setObjectName("Muted")
        head.addSpacing(8)
        head.addWidget(self.count)
        head.addStretch(1)
        root.addLayout(head)

        tab_row = QHBoxLayout()
        tab_row.setSpacing(8)
        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        self.buy_tab = QPushButton("我买到的")
        self.sell_tab = QPushButton("我卖出的")
        for btn, mode in ((self.buy_tab, "buy"), (self.sell_tab, "sell")):
            btn.setProperty("role", "tab")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(34)
            btn.clicked.connect(lambda _checked=False, m=mode: self._set_mode(m))
            self.tab_group.addButton(btn)
            tab_row.addWidget(btn)
        tab_row.addStretch(1)
        self.buy_tab.setChecked(True)
        root.addLayout(tab_row)

        hint = QLabel("交易完成后可以给本次交易打 1–5 星，评分会计入对方的信誉值。")
        hint.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        hint.setWordWrap(True)
        root.addWidget(hint)

        self.list_widget = QWidget()
        self.list_layout = QVBoxLayout(self.list_widget)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(10)
        self.list_layout.addStretch(1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(self.list_widget)
        root.addWidget(self.scroll, 1)

        self.empty = EmptyState("还没有交易记录",
                                "卖家标记售出并选择买家后，这笔交易会出现在这里",
                                art_factory=TradesOrbit)
        root.addWidget(self.empty, 1)
        self.empty.hide()

    def _set_mode(self, mode):
        self._mode = mode
        self.buy_tab.setChecked(mode == "buy")
        self.sell_tab.setChecked(mode == "sell")
        self._render()

    def reload(self):
        self.count.setText("正在加载…")
        self.tasks.run(lambda: self.client.call("trade.list"),
                       self._on_list, self._on_error)

    def _on_list(self, data):
        self._all_items = data.get("items") or []
        # 首次进入/切换后，如果当前标签没有记录而另一个有，自动切到有记录的那边
        has_buy = any(t.get("my_role") == "buyer" for t in self._all_items)
        has_sell = any(t.get("my_role") == "seller" for t in self._all_items)
        if self._mode == "buy" and not has_buy and has_sell:
            self._mode = "sell"
        elif self._mode == "sell" and not has_sell and has_buy:
            self._mode = "buy"
        self.buy_tab.setChecked(self._mode == "buy")
        self.sell_tab.setChecked(self._mode == "sell")
        self._render()

    def _on_error(self, code, message):
        self.count.setText("加载失败 · " + message)

    def _render(self):
        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.rating_widgets = {}
        all_items = self._all_items
        buy_n = sum(1 for t in all_items if t.get("my_role") == "buyer")
        sell_n = sum(1 for t in all_items if t.get("my_role") == "seller")
        self.count.setText(f"共 {len(all_items)} 笔 · 买入 {buy_n} / 卖出 {sell_n}")
        items = [t for t in all_items
                 if (t.get("my_role") == "buyer") == (self._mode == "buy")]
        self.empty.setVisible(not items)
        self.scroll.setVisible(bool(items))
        for trade in items:
            self.list_layout.insertWidget(self.list_layout.count() - 1, self._trade_card(trade))

    def _trade_card(self, trade: dict) -> QWidget:
        card = QFrame()
        card.setObjectName("Panel")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(12)
        thumb = decode_pixmap(trade.get("thumb") or "")
        if thumb is not None and not thumb.isNull():
            pic = QLabel()
            pic.setFixedSize(92, 68)
            pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
            pic.setPixmap(crop_cover(thumb, 92, 68))
            pic.setStyleSheet("background:#ECEFEB;border-radius:4px;")
            top.addWidget(pic)

        info = QVBoxLayout()
        info.setSpacing(3)
        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        title = QLabel(trade.get("title") or "")
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setWordWrap(True)
        title.setStyleSheet("font-weight:600;font-size:11.5pt;")
        title_row.addWidget(title, 1)
        role_key = trade.get("my_role")
        role = QLabel("买入" if role_key == "buyer" else "卖出")
        if role_key == "buyer":
            role.setStyleSheet("background:#EAF7EF;color:#12613C;border-radius:3px;"
                               "padding:2px 8px;font-size:9pt;")
        else:
            role.setStyleSheet("background:#FFF4E5;color:#864006;border-radius:3px;"
                               "padding:2px 8px;font-size:9pt;")
        title_row.addWidget(role, 0, Qt.AlignmentFlag.AlignTop)
        info.addLayout(title_row)

        line = QHBoxLayout()
        price = QLabel(fmt_price(trade.get("price")))
        price.setStyleSheet("font-weight:700;font-size:12pt;")
        line.addWidget(price)
        line.addStretch(1)
        when = QLabel(short_time(trade.get("created_at", "")))
        when.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        line.addWidget(when)
        info.addLayout(line)

        friend = trade.get("counterpart") or {}
        who = "卖家" if role_key == "buyer" else "买家"
        cp = QLabel(f"{who}：{friend.get('nickname', '用户')}  @{friend.get('username', '')}")
        cp.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        info.addWidget(cp)
        top.addLayout(info, 1)
        lay.addLayout(top)
        lay.addWidget(hdivider())

        rating_row = QHBoxLayout()
        rating_row.setSpacing(6)
        mine = int(trade.get("my_rating") or 0)
        label = QLabel("我的评分")
        label.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        rating_row.addWidget(label)
        stars = StarRating(mine, enabled=mine == 0)
        if mine == 0:
            stars.rated.connect(
                lambda score, tid=int(trade["id"]), widget=stars: self._rate(tid, widget, score))
        self.rating_widgets[int(trade["id"])] = stars
        rating_row.addWidget(stars)
        if mine:
            done = QLabel(f"{mine} 星")
            done.setStyleSheet(f"color:{SUCCESS};font-size:10pt;font-weight:600;")
            rating_row.addWidget(done)
        else:
            tip = QLabel("点击星星打分")
            tip.setStyleSheet(f"color:{MUTED};font-size:10pt;")
            rating_row.addWidget(tip)
        rating_row.addStretch(1)
        other = int(trade.get("other_rating") or 0)
        other_label = QLabel("对方评分：" + (f"{other} 星" if other else "尚未评分"))
        other_label.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        rating_row.addWidget(other_label)
        lay.addLayout(rating_row)
        return card

    def _rate(self, trade_id, widget, score):
        def done(data):
            self.rating_changed.emit()
            self.reload()

        def fail(code, message):
            widget.set_value(0, enabled=True)
            QMessageBox.warning(self, "评分失败", message)

        self.tasks.run(
            lambda: self.client.call("trade.rate", transaction_id=trade_id, rating=score),
            done, fail)


class AISettingsPage(QWidget):
    """AI 管理（仅管理员可见）：服务商、接口地址、模型、Key，保存后服务端立即热加载。"""

    changed = pyqtSignal()

    def __init__(self, client, parent=None):
        super().__init__(parent)
        self.client = client
        self.tasks = TaskRunner(self)
        self._loading = False
        self._admin = False
        self._has_key = False
        self._presets = []
        self._build()
        self.reload()

    # ------------------------------------------------------------------ 构建
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        title = SectionTitle("AI 管理")
        root.addWidget(title)

        card = QFrame()
        card.setObjectName("Panel")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        head = QHBoxLayout()
        card_title = QLabel("AI 能力")
        card_title.setObjectName("H2")
        head.addWidget(card_title)
        self.state_chip = QLabel("本地兜底")
        self.state_chip.setStyleSheet(
            "background:#E9EDE9; color:#444D51; border-radius:3px; padding:2px 10px; font-size:10pt;")
        head.addWidget(self.state_chip)
        head.addStretch(1)
        layout.addLayout(head)

        form = QGridLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(8)
        form.setColumnMinimumWidth(0, 76)
        form.setColumnStretch(1, 1)

        self.chk_enabled = QCheckBox("启用 AI 能力（关闭后一律使用本地兜底）")
        form.addWidget(self._label("启用"), 0, 0)
        form.addWidget(self.chk_enabled, 0, 1)

        self.provider_box = Combo()
        form.addWidget(self._label("服务商"), 1, 0)
        form.addWidget(self.provider_box, 1, 1)
        self.provider_box.currentIndexChanged.connect(self._on_provider_changed)

        self.base_edit = QLineEdit()
        self.base_edit.setPlaceholderText("https://api.deepseek.com/v1")
        form.addWidget(self._label("接口地址"), 2, 0)
        form.addWidget(self.base_edit, 2, 1)
        form.addWidget(self._hint("OpenAI 兼容接口，通常以 /v1 结尾；本地模型填 http://127.0.0.1:11434/v1"),
                       3, 1)

        self.model_edit = QLineEdit()
        self.model_edit.setPlaceholderText("deepseek-chat")
        form.addWidget(self._label("模型名称"), 4, 0)
        form.addWidget(self.model_edit, 4, 1)
        form.addWidget(self._hint("按服务商填写，例如 deepseek-chat、qwen-plus、gpt-4o-mini"), 5, 1)

        key_row = QHBoxLayout()
        key_row.setSpacing(8)
        self.key_edit = QLineEdit()
        self.key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_edit.setPlaceholderText("填这里，保存后只存在服务器端")
        key_row.addWidget(self.key_edit, 1)
        self.show_key = QCheckBox("显示")
        self.show_key.toggled.connect(self._toggle_key_echo)
        key_row.addWidget(self.show_key)
        self.clear_key = QCheckBox("清除已保存的 Key")
        self.clear_key.hide()
        key_row.addWidget(self.clear_key)
        form.addWidget(self._label("API Key"), 6, 0)
        form.addLayout(key_row, 6, 1)
        self.key_hint = self._hint("")
        form.addWidget(self.key_hint, 7, 1)

        self.timeout_box = QSpinBox()
        self.timeout_box.setRange(5, 180)
        self.timeout_box.setValue(40)
        self.timeout_box.setSuffix(" 秒")
        self.timeout_box.setFixedWidth(96)
        form.addWidget(self._label("超时"), 8, 0)
        form.addWidget(self.timeout_box, 8, 1, Qt.AlignmentFlag.AlignLeft)
        layout.addLayout(form)

        layout.addWidget(hdivider())

        self.message = QLabel("")
        self.message.setWordWrap(True)
        self.message.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        layout.addWidget(self.message)

        buttons = QHBoxLayout()
        self.test_btn = QPushButton("测试连接")
        self.test_btn.setProperty("role", "ghost")
        self.test_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.test_btn.clicked.connect(self.test_connection)
        self.save_btn = ActionButton("保存设置")
        self.save_btn.setFixedWidth(120)
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.clicked.connect(self.save)
        buttons.addWidget(self.test_btn)
        buttons.addWidget(self.save_btn)
        buttons.addStretch(1)
        self.role_label = QLabel("")
        self.role_label.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        buttons.addWidget(self.role_label)
        layout.addLayout(buttons)

        self.notice = QLabel("")
        self.notice.setWordWrap(True)
        self.notice.setStyleSheet("color:#864006; font-size:10pt;")
        self.notice.hide()
        layout.addWidget(self.notice)

        root.addWidget(card)

        server_card = QFrame()
        server_card.setObjectName("Panel")
        server_layout = QVBoxLayout(server_card)
        server_layout.setContentsMargins(24, 18, 24, 18)
        server_layout.setSpacing(6)
        server_title = QLabel("服务器信息")
        server_title.setObjectName("H2")
        server_layout.addWidget(server_title)
        self.server_info = QLabel("")
        self.server_info.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        self.server_info.setWordWrap(True)
        server_layout.addWidget(self.server_info)
        tip = QLabel("提示：Key 只保存在服务器端数据库，不会推送给其他客户端；"
                     "换机器部署时在对应服务器上重新填写即可。")
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#535B60; font-size:10pt;")
        server_layout.addWidget(tip)
        root.addWidget(server_card)
        root.addStretch(1)

    @staticmethod
    def _label(text: str) -> QLabel:
        label = QLabel(text)
        label.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return label

    @staticmethod
    def _hint(text: str) -> QLabel:
        label = QLabel(text)
        label.setWordWrap(True)
        label.setStyleSheet("color:#535B60; font-size:10pt;")
        return label

    # ------------------------------------------------------------------ 数据
    def reload(self):
        self.tasks.run(lambda: self.client.call("settings.get"),
                       self._on_loaded, self._on_error)

    def _on_loaded(self, data):
        ai = data.get("ai") or {}
        self._admin = bool(ai.get("is_admin"))
        self._presets = ai.get("presets") or []
        self._loading = True
        self.provider_box.clear()
        for preset in self._presets:
            self.provider_box.addItem(preset["name"], preset["id"])
        self.provider_box.addItem("自定义", "custom")
        provider = ai.get("provider") or "custom"
        index = self.provider_box.findData(provider)
        self.provider_box.setCurrentIndex(index if index >= 0 else self.provider_box.count() - 1)

        self.chk_enabled.setChecked(bool(ai.get("enabled")))
        self.base_edit.setText(ai.get("base_url", ""))
        self.model_edit.setText(ai.get("model", ""))
        self.timeout_box.setValue(int(ai.get("timeout", 40) or 40))
        self._loading = False

        self._has_key = bool(ai.get("has_key"))
        self.clear_key.setVisible(self._has_key)
        self.clear_key.setChecked(False)
        self.key_edit.clear()
        self.key_edit.setPlaceholderText(
            f"已保存 {ai.get('key_hint')}，留空表示不修改" if self._has_key else "填这里，保存后只存在服务器端")

        self._render_state(ai)
        user = self.client.user or {}
        self.role_label.setText(
            f"{user.get('nickname', '')} · {'管理员' if self._admin else '普通用户'}")
        self.server_info.setText(
            f"地址 {self.client.host}:{self.client.port}　|　"
            f"数据库 data/trade.db　|　Key 保存于服务器 settings 表")
        self._apply_permissions()
        if not self._admin:
            self.notice.setText("当前账号不是管理员。只有第一个注册的账号（管理员）可以修改服务器级 AI 配置，"
                                "你可以查看当前状态，但不能保存。")
            self.notice.show()

    def _render_state(self, ai: dict):
        running = bool(ai.get("enabled") and ai.get("has_key") and ai.get("base_url"))
        if running:
            self.state_chip.setText("已启用 · 真实模型")
            self.state_chip.setStyleSheet(
                f"background:#EAFBF1; color:{SUCCESS}; border-radius:3px; padding:2px 10px; font-size:10pt;")
            text = f"当前生效：{ai.get('model')}（{ai.get('key_hint')}）"
        elif not ai.get("enabled"):
            self.state_chip.setText("已关闭")
            self.state_chip.setStyleSheet(
                "background:#E9EDE9; color:#444D51; border-radius:3px; padding:2px 10px; font-size:10pt;")
            text = "当前生效：本地兜底（AI 能力已关闭）"
        else:
            self.state_chip.setText("本地兜底")
            self.state_chip.setStyleSheet(
                "background:#FFF4E5; color:#864006; border-radius:3px; padding:2px 10px; font-size:10pt;")
            text = "当前生效：本地兜底（未填写 API Key）"
        if ai.get("updated_at"):
            text += f"　|　最近保存：{ai['updated_at']}"
        self.message.setText(text)
        self.message.setStyleSheet(f"color:{MUTED}; font-size:10pt;")

    def _apply_permissions(self):
        for widget in (self.chk_enabled, self.provider_box, self.base_edit, self.model_edit,
                       self.key_edit, self.show_key, self.timeout_box, self.test_btn,
                       self.save_btn, self.clear_key):
            widget.setEnabled(self._admin)

    def _on_error(self, code, message):
        self.message.setText(message)
        self.message.setStyleSheet(f"color:{DANGER}; font-size:10pt;")

    # ------------------------------------------------------------------ 交互
    def _toggle_key_echo(self, shown: bool):
        self.key_edit.setEchoMode(
            QLineEdit.EchoMode.Normal if shown else QLineEdit.EchoMode.Password)

    def _on_provider_changed(self):
        if self._loading:
            return
        preset_id = self.provider_box.currentData()
        preset = next((p for p in self._presets if p["id"] == preset_id), None)
        if preset:
            self.base_edit.setText(preset["base_url"])
            self.model_edit.setText(preset["model"])

    def _payload(self) -> dict:
        payload = {
            "enabled": self.chk_enabled.isChecked(),
            "base_url": self.base_edit.text().strip(),
            "model": self.model_edit.text().strip(),
            "timeout": self.timeout_box.value(),
        }
        key = self.key_edit.text().strip()
        if key:
            payload["api_key"] = key
        if self.clear_key.isChecked():
            payload["clear_key"] = True
        return payload

    def save(self):
        self.message.setText("保存中…")
        self.message.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        self._set_busy(True)
        self.tasks.run(lambda: self.client.call("settings.save", **self._payload()),
                       self._on_saved, self._on_save_error)

    def _on_saved(self, data):
        self._set_busy(False)
        ai = data.get("ai") or {}
        self._on_loaded({"ai": ai})
        state = "已启用，下一个请求开始调用真实模型" if data.get("ai", {}).get("effective") else "已保存（当前仍是本地兜底）"
        self.message.setText(f"保存成功：{state}")
        self.message.setStyleSheet(f"color:{SUCCESS}; font-size:10pt;")
        self.key_edit.clear()
        self.clear_key.setChecked(False)
        self.changed.emit()

    def _on_save_error(self, code, message):
        self._set_busy(False)
        self.message.setText(message)
        self.message.setStyleSheet(f"color:{DANGER}; font-size:10pt;")

    def test_connection(self):
        self.message.setText("正在连接上游模型…")
        self.message.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        self.test_btn.setEnabled(False)
        self.test_btn.setText("测试中…")
        payload = {"base_url": self.base_edit.text().strip(),
                   "model": self.model_edit.text().strip(),
                   "timeout": self.timeout_box.value()}
        key = self.key_edit.text().strip()
        if key:
            payload["api_key"] = key
        self.tasks.run(lambda: self.client.call("settings.test", **payload),
                       self._on_tested, self._on_test_error)

    def _on_tested(self, data):
        self.test_btn.setEnabled(True)
        self.test_btn.setText("测试连接")
        self.message.setText(
            f"连接成功 · {data.get('latency_ms')} ms · 模型 {data.get('model')} 返回：{data.get('reply')}")
        self.message.setStyleSheet(f"color:{SUCCESS}; font-size:10pt;")

    def _on_test_error(self, code, message):
        self.test_btn.setEnabled(True)
        self.test_btn.setText("测试连接")
        self.message.setText(message)
        self.message.setStyleSheet(f"color:{DANGER}; font-size:10pt;")

    def _set_busy(self, busy: bool):
        self.save_btn.setEnabled(not busy and self._admin)
        self.save_btn.setText("保存中…" if busy else "保存设置")


class SettingsPage(QWidget):
    """设置：客户端调整（显示/主题/存储）+ 账号与隐私（原个人中心）。"""

    display_mode_changed = pyqtSignal(str)
    theme_changed = pyqtSignal(str)

    def __init__(self, client, profile=None, parent=None):
        super().__init__(parent)
        self.client = client
        self.tasks = TaskRunner(self)
        self.profile = profile or ProfilePage(client)
        self._display_mode = "window"
        self._theme_mode = "day"

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)
        root.addWidget(SectionTitle("设置"))

        tabs = QHBoxLayout()
        tabs.setSpacing(8)
        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        self.general_btn = QPushButton("客户端设置")
        self.account_btn = QPushButton("账号与隐私")
        for btn in (self.general_btn, self.account_btn):
            btn.setProperty("role", "tab")
            btn.setCheckable(True)
            btn.setFixedHeight(34)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.tab_group.addButton(btn)
            tabs.addWidget(btn)
        tabs.addStretch(1)
        root.addLayout(tabs)

        self.pages = QStackedWidget()
        self.general_page = self._build_general()
        self.pages.addWidget(self.general_page)
        self.pages.addWidget(self.profile)
        root.addWidget(self.pages, 1)

        self.general_btn.setChecked(True)
        self.general_btn.clicked.connect(lambda: self.show_section("general"))
        self.account_btn.clicked.connect(lambda: self.show_section("account"))
        self._load_preferences()

    def _build_general(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        display_card = QFrame()
        display_card.setObjectName("Panel")
        d_layout = QVBoxLayout(display_card)
        d_layout.setContentsMargins(24, 18, 24, 18)
        d_layout.setSpacing(12)
        d_title = QLabel("客户端显示")
        d_title.setObjectName("H2")
        d_layout.addWidget(d_title)

        display_group = QButtonGroup(self)
        display_group.setExclusive(True)
        self.display_group = display_group
        row = QHBoxLayout()
        row.setSpacing(8)
        label = QLabel("窗口尺寸")
        label.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        label.setFixedWidth(78)
        row.addWidget(label)
        self.window_btn = QPushButton("窗口")
        self.fullscreen_btn = QPushButton("全屏")
        for btn, mode in ((self.window_btn, "window"), (self.fullscreen_btn, "fullscreen")):
            btn.setProperty("role", "chip")
            btn.setCheckable(True)
            btn.setMinimumWidth(86)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, m=mode: self._choose_display(m))
            display_group.addButton(btn)
            row.addWidget(btn)
        row.addStretch(1)
        d_layout.addLayout(row)

        theme_group = QButtonGroup(self)
        theme_group.setExclusive(True)
        self.theme_group = theme_group
        row = QHBoxLayout()
        row.setSpacing(8)
        label = QLabel("显示主题")
        label.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        label.setFixedWidth(78)
        row.addWidget(label)
        self.day_btn = QPushButton("日间")
        self.night_btn = QPushButton("夜间")
        for btn, mode in ((self.day_btn, "day"), (self.night_btn, "night")):
            btn.setProperty("role", "chip")
            btn.setCheckable(True)
            btn.setMinimumWidth(86)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, m=mode: self._choose_theme(m))
            theme_group.addButton(btn)
            row.addWidget(btn)
        row.addStretch(1)
        d_layout.addLayout(row)

        hint = QLabel("全屏后可切回窗口；主题与窗口模式会保存到本机配置。")
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        d_layout.addWidget(hint)
        layout.addWidget(display_card)

        storage_card = QFrame()
        storage_card.setObjectName("Panel")
        s_layout = QVBoxLayout(storage_card)
        s_layout.setContentsMargins(24, 18, 24, 18)
        s_layout.setSpacing(10)
        s_title = QLabel("软件存储地址")
        s_title.setObjectName("H2")
        s_layout.addWidget(s_title)
        self.storage_label = QLabel(str(DATA_DIR))
        self.storage_label.setWordWrap(True)
        self.storage_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.storage_label.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        s_layout.addWidget(self.storage_label)
        self.storage_hint = QLabel("当前客户端数据目录（近期浏览记录、本机配置等）。")
        self.storage_hint.setWordWrap(True)
        self.storage_hint.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        s_layout.addWidget(self.storage_hint)
        storage_buttons = QHBoxLayout()
        storage_buttons.setSpacing(8)
        self.open_storage_btn = QPushButton("打开存储目录")
        self.open_storage_btn.setProperty("role", "ghost")
        self.open_storage_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_storage_btn.clicked.connect(self._open_storage_dir)
        storage_buttons.addWidget(self.open_storage_btn)
        self.copy_storage_btn = QPushButton("复制路径")
        self.copy_storage_btn.setProperty("role", "ghost")
        self.copy_storage_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_storage_btn.clicked.connect(self._copy_storage_path)
        storage_buttons.addWidget(self.copy_storage_btn)
        storage_buttons.addStretch(1)
        s_layout.addLayout(storage_buttons)
        layout.addWidget(storage_card)

        about_card = QFrame()
        about_card.setObjectName("Panel")
        a_layout = QVBoxLayout(about_card)
        a_layout.setContentsMargins(24, 16, 24, 16)
        a_layout.setSpacing(6)
        about_title = QLabel("关于客户端")
        about_title.setObjectName("H2")
        a_layout.addWidget(about_title)
        self.about_label = QLabel("")
        self.about_label.setStyleSheet(f"color:{MUTED};font-size:10pt;")
        self.about_label.setWordWrap(True)
        a_layout.addWidget(self.about_label)
        layout.addWidget(about_card)
        layout.addStretch(1)
        return page

    def _load_preferences(self):
        prefs = load_config().get("client") or {}
        mode = str(prefs.get("display_mode") or "window")
        theme_mode = str(prefs.get("theme") or "day")
        self._display_mode = mode if mode in ("window", "fullscreen") else "window"
        self._theme_mode = theme_mode if theme_mode in ("day", "night") else "day"
        self.window_btn.setChecked(self._display_mode == "window")
        self.fullscreen_btn.setChecked(self._display_mode == "fullscreen")
        self.day_btn.setChecked(self._theme_mode == "day")
        self.night_btn.setChecked(self._theme_mode == "night")
        self.storage_label.setText(str(DATA_DIR))
        try:
            from version import APP_VERSION
            version = APP_VERSION
        except Exception:  # noqa: BLE001
            version = ""
        self.about_label.setText(
            f"校园易物客户端 v{version}　·　服务器 {self.client.host}:{self.client.port}")

    def _choose_display(self, mode):
        if mode not in ("window", "fullscreen"):
            return
        self._display_mode = mode
        cfg = load_config()
        cfg.setdefault("client", {})["display_mode"] = mode
        save_config(cfg)
        self._load_preferences()
        self.display_mode_changed.emit(mode)

    def _choose_theme(self, mode):
        if mode not in ("day", "night"):
            return
        self._theme_mode = mode
        cfg = load_config()
        cfg.setdefault("client", {})["theme"] = mode
        save_config(cfg)
        self._load_preferences()
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(theme.style_sheet(mode))
        self.theme_changed.emit(mode)

    def _open_storage_dir(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(DATA_DIR)))

    def _copy_storage_path(self):
        QApplication.clipboard().setText(str(DATA_DIR))
        self.storage_hint.setText("已复制存储路径。")

    def show_section(self, key: str):
        if key == "account":
            self.pages.setCurrentIndex(1)
            self.account_btn.setChecked(True)
            self.general_btn.setChecked(False)
        else:
            self.pages.setCurrentIndex(0)
            self.general_btn.setChecked(True)
            self.account_btn.setChecked(False)

    def reload(self):
        self._load_preferences()
