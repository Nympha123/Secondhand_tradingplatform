"""主窗口：顶部搜索栏 + 左侧导航 + 六个功能页面。"""
import json
import os
import urllib.request

from PyQt6.QtCore import Qt, QSize, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QIcon
from PyQt6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit,
                             QMainWindow, QMessageBox, QPushButton, QScrollArea, QStackedWidget,
                             QToolButton, QVBoxLayout, QWidget)

from client.browse_history import make_placeholder, record_view
from client.ui.dialogs import AssistantPage, DetailPage, PublishPage
from client.ui.pages import (FavoritesPage, HomePage, MessagesPage, MyProductsPage,
                             ProfilePage, SettingsPage, TradesPage, AISettingsPage)
from client.ui.tasks import TaskRunner
from client.ui.theme import ACCENT, ACCENT_SOFT, MUTED, repolish
from client.ui.visual import (ActionButton, DotField, symbol,
                               button_icon, brand_mark, PageSignal)
from client.ui.widgets import Toast, hdivider

NAV_ITEMS = ["首页", "我的收藏", "我的发布", "我的消息", "个人中心", "设置", "小易", "交易历史", "AI 管理"]
NAV_ICON_KEYS = {"小易": "AI 客服", "AI 管理": "ai"}
PAGE_HOME, PAGE_FAVORITES, PAGE_MINE, PAGE_MESSAGES, PAGE_PROFILE, PAGE_SETTINGS, PAGE_ASSISTANT = range(7)
PAGE_TRADES = 7  # 交易历史（导航项）
PAGE_AI_ADMIN = 8  # AI 管理（仅管理员可见）
PAGE_DETAIL = 9  # 商品详情独立页面（不在侧栏显示，由商品卡片/小易进入）
PAGE_PUBLISH = 10  # 发布二手商品独立页面（不在侧栏显示）
# 侧栏显示顺序：小易放在首页和我的收藏之间（页面索引保持不变，避免影响既有跳转）
NAV_ORDER = [PAGE_HOME, PAGE_ASSISTANT, PAGE_FAVORITES, PAGE_MINE, PAGE_MESSAGES,
             PAGE_TRADES, PAGE_SETTINGS]




_UPDATE_CHECK_STARTED = False
_UPDATE_PROMPTED = False
_UPDATE_TASK = None


def _prompt_update(parent, data):
    """有新版本时弹一次更新提示；返回新版本号（没有更新或已提示过返回空串）。"""
    global _UPDATE_PROMPTED
    from version import APP_VERSION, is_newer
    info = (data or {}).get("windows") or {}
    latest = str(info.get("version") or (data or {}).get("version") or "")
    if not latest or not is_newer(latest, APP_VERSION) or _UPDATE_PROMPTED:
        return ""
    _UPDATE_PROMPTED = True
    notes = data.get("notes") or []
    text = "\n".join("• " + str(n) for n in notes)
    box = QMessageBox(parent)
    box.setWindowTitle("发现新版本")
    box.setIcon(QMessageBox.Icon.Information)
    box.setText(f"发现新版本 v{latest}（当前 v{APP_VERSION}）")
    box.setInformativeText(f"更新内容：\n{text}\n\n是否前往下载安装包？")
    download = box.addButton("立即下载", QMessageBox.ButtonRole.AcceptRole)
    box.addButton("稍后再说", QMessageBox.ButtonRole.RejectRole)
    box.exec()
    if box.clickedButton() is download:
        url = str(info.get("url") or (data or {}).get("web_url") or "")
        if url:
            QDesktopServices.openUrl(QUrl(url))
    return latest


def start_startup_update_check(parent, delay_ms=2500):
    """每次程序启动只在登录窗口显示后自动检测一次更新；失败静默。"""
    global _UPDATE_CHECK_STARTED, _UPDATE_TASK
    if _UPDATE_CHECK_STARTED:
        return
    _UPDATE_CHECK_STARTED = True

    def run():
        global _UPDATE_TASK
        from version import APP_VERSION, UPDATE_MANIFEST_URL
        url = os.environ.get("CT_UPDATE_URL") or UPDATE_MANIFEST_URL

        def fetch():
            req = urllib.request.Request(
                url, headers={"User-Agent": f"CampusTradeDesktop/{APP_VERSION}"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                return json.loads(resp.read().decode("utf-8"))

        _UPDATE_TASK = TaskRunner(parent)
        _UPDATE_TASK.run(fetch, lambda data: _prompt_update(parent, data),
                         lambda code, message: None)

    QTimer.singleShot(delay_ms, run)

class SearchBar(QLineEdit):
    """顶部搜索栏：放大镜与 AI 图标用栏内自绘按钮，便于精确控制大小与右侧留白。"""

    ICON_SIZE = 24
    BUTTON_SIZE = 32
    RIGHT_VISIBLE_GAP = 12  # 图标右缘到搜索栏右边界的距离 = 半个图标大小

    def __init__(self, parent=None):
        super().__init__(parent)
        self.search_button = QToolButton(self)
        self.ai_button = QToolButton(self)
        for button, icon_key, tip in (
                (self.search_button, "search", "普通搜索"),
                (self.ai_button, "ai", "AI 语义搜索")):
            button.setIcon(QIcon(symbol(icon_key, self.ICON_SIZE)))
            button.setIconSize(QSize(self.ICON_SIZE, self.ICON_SIZE))
            button.setToolTip(tip)
            button.setAccessibleName(tip)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.setAutoRaise(True)
            button.setFixedSize(self.BUTTON_SIZE, self.BUTTON_SIZE)
            button.setStyleSheet(
                "QToolButton {background:transparent;border:none;padding:0;border-radius:16px;}"
                "QToolButton:hover {background:#E4E9E3;}"
                "QToolButton:pressed {background:#D9DFD8;}")
        self._place_buttons()

    def _place_buttons(self):
        gap = self.RIGHT_VISIBLE_GAP - (self.BUTTON_SIZE - self.ICON_SIZE) // 2
        ai_x = self.width() - gap - self.BUTTON_SIZE
        search_x = ai_x - 2 - self.BUTTON_SIZE
        y = (self.height() - self.BUTTON_SIZE) // 2
        self.search_button.move(search_x, y)
        self.ai_button.move(ai_x, y)
        self.search_button.raise_()
        self.ai_button.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_buttons()


class MainWindow(QMainWindow):
    logged_out = pyqtSignal()

    def __init__(self, client):
        super().__init__()
        self.client = client
        self.is_guest = not bool(getattr(client, "token", None))
        self.is_admin = bool((getattr(client, "user", None) or {}).get("is_admin")) and not self.is_guest
        self.tasks = TaskRunner(self)
        self.meta = {"categories": [], "conditions": [], "ai_ready": False}
        self.pages = []
        self.nav_buttons = [None] * len(NAV_ITEMS)
        self.unread = 0
        self._unread_busy = False
        self._detail_return_index = PAGE_HOME
        self._publish_return_index = PAGE_HOME

        from version import APP_VERSION
        self.setWindowTitle(f"校园易物 · 校园二手交易平台 v{APP_VERSION}")
        space = self.screen().availableGeometry()
        self.setMinimumSize(1000, 610)
        self.resize(min(1320, space.width()-24), min(860, space.height()-56))
        self._build()
        self._refresh_search_placeholder()
        self._load_meta()
        self._refresh_profile()
        self.home.reload()
        self._refresh_unread()
        self._unread_timer = QTimer(self)
        self._unread_timer.timeout.connect(self._refresh_unread)
        self._unread_timer.start(15000)

    # ------------------------------------------------------------ 版本更新
    def _handle_update_manifest(self, data, manual=False):
        """兼容测试/人工调试入口；真正的自动检测在 app 启动时只跑一次。"""
        latest = _prompt_update(self, data)
        if latest:
            self._last_update_prompt = latest

    # ------------------------------------------------------------------ 构建
    def _build(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_header())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self._build_sidebar())
        body.addWidget(self._build_pages(), 1)
        root.addLayout(body, 1)

        self.statusBar().showMessage("已连接服务器")
        self.toast = Toast(central)
        self.detail.purchased.connect(self.toast.show_text)
        # 极简点线动画背景：铺在整个主窗口纯色底（#F3F4F1）上、卡片与文字下方
        self.dot_field = DotField(central)

    def _build_header(self) -> QWidget:
        header = QWidget()
        header.setObjectName("Header")
        header.setFixedHeight(68)
        layout = QHBoxLayout(header)
        layout.setContentsMargins(20, 12, 20, 12)
        layout.setSpacing(12)

        logo = QLabel()
        logo.setPixmap(brand_mark())
        logo.setObjectName("LogoBadge")
        logo.setFixedSize(40, 40)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(logo)

        brand = QVBoxLayout()
        brand.setSpacing(0)
        name = QLabel("校园易物")
        name.setStyleSheet("font-size:12.5pt; font-weight:700;")
        sub = QLabel("C A M P U S   T R A D E")
        sub.setStyleSheet(f"color:{MUTED}; font-family:Bahnschrift;font-weight:600;font-size:10pt;")
        brand.addWidget(name)
        brand.addWidget(sub)
        layout.addLayout(brand)
        layout.addSpacing(24)

        self.search = SearchBar()
        self.search.setObjectName("TopSearch")
        self.search.setAccessibleName("搜索商品")
        self.search.setPlaceholderText("搜索商品…")
        self.search.setFixedHeight(44)
        self.search.setMinimumWidth(180)
        # 参考新样式：圆角浅灰底搜索栏，放大镜+AI 图标放在栏内右侧
        self.search.setStyleSheet(
            "QLineEdit#TopSearch {"
            "background:#F1F3EF; border:1px solid #E3E7E2; border-radius:22px;"
            "padding:0 82px 0 16px; font-size:11pt; color:#181B1D;"
            "selection-background-color:#181B1D; selection-color:white;"
            "placeholder-text-color:#79807C; }"
            "QLineEdit#TopSearch:hover {background:#ECEFEA; border-color:#D5DBD5;}")
        self.search.search_button.clicked.connect(self.do_search)
        self.search.ai_button.clicked.connect(self.do_semantic_search)
        self.search.returnPressed.connect(self.do_search)
        layout.addWidget(self.search, 1)

        layout.addSpacing(10)
        publish = ActionButton("＋ 发布商品")
        publish.setFixedHeight(38)
        publish.setCursor(Qt.CursorShape.PointingHandCursor)
        publish.clicked.connect(self.open_publish)
        if self.is_guest:
            publish.setEnabled(False)
            publish.setToolTip("游客模式仅支持浏览，登录后可发布商品")
        layout.addWidget(publish)
        return header

    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(196)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 18, 14, 16)
        layout.setSpacing(6)

        user = self.client.user or {}
        nickname = "游客" if self.is_guest else (user.get("nickname") or user.get("username") or "同学")
        who = QWidget()
        who_layout = QHBoxLayout(who)
        who_layout.setContentsMargins(6, 0, 6, 8)
        who_layout.setSpacing(10)
        initial = QLabel(nickname[0])
        initial.setFixedSize(40, 40)
        initial.setAlignment(Qt.AlignmentFlag.AlignCenter)
        initial.setStyleSheet("background:#ECEFEB; color:#181B1D; border-radius:12px;"
                              "font-weight:700; font-size:13pt;")
        who_layout.addWidget(initial)
        text = QVBoxLayout()
        text.setSpacing(0)
        nick = QLabel(nickname)
        nick.setStyleSheet("font-weight:600; font-size:10pt;")
        handle = QLabel("未登录 · 仅浏览" if self.is_guest else "@" + str(user.get("username", "")))
        handle.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        text.addWidget(nick)
        text.addWidget(handle)
        who_layout.addLayout(text)
        who_layout.addStretch(1)
        layout.addWidget(who)
        layout.addWidget(hdivider())
        layout.addSpacing(8)

        order = list(NAV_ORDER)
        if self.is_admin:
            order.append(PAGE_AI_ADMIN)
        for index in order:
            label = NAV_ITEMS[index]
            btn = QPushButton(f"    {label}")
            btn.setProperty("role", "nav")
            btn.setProperty("active", index == PAGE_HOME)
            btn.setCheckable(True)
            btn.setChecked(index == PAGE_HOME)
            button_icon(btn, NAV_ICON_KEYS.get(label, label))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(44)
            btn.clicked.connect(lambda _, i=index: self.switch_page(i))
            layout.addWidget(btn)
            self.nav_buttons[index] = btn
            if self.is_guest and index != PAGE_HOME:
                btn.setEnabled(False)
                btn.setToolTip("游客模式仅支持浏览，登录后可使用该功能")
        self.ai_nav_btn = self.nav_buttons[PAGE_AI_ADMIN] if self.is_admin else None

        layout.addStretch(1)
        layout.addWidget(hdivider())
        layout.addSpacing(6)

        logout = QPushButton("    返回登录" if self.is_guest else "    退出登录")
        logout.setProperty("role", "nav")
        logout.setFixedHeight(40)
        logout.setCursor(Qt.CursorShape.PointingHandCursor)
        button_icon(logout, "退出登录")
        logout.clicked.connect(self.do_logout)
        layout.addWidget(logout)
        return sidebar

    def _build_pages(self) -> QWidget:
        wrapper = QWidget()
        layout = QVBoxLayout(wrapper)
        layout.setContentsMargins(24, 20, 24, 16)
        layout.setSpacing(0)

        self.stack = QStackedWidget()
        self.home = HomePage(self.client)
        self.favorites = FavoritesPage(self.client)
        self.my_products = MyProductsPage(self.client)
        self.messages = MessagesPage(self.client)
        self.profile = ProfilePage(self.client)
        # 原个人中心已移入设置 → 账号与隐私（同一个 ProfilePage 实例）
        self.settings = SettingsPage(self.client, profile=self.profile)
        settings_scroll = QScrollArea()
        settings_scroll.setWidgetResizable(True)
        settings_scroll.setWidget(self.settings)
        self.settings_scroll = settings_scroll
        # 小易 AI 客服：独立页面，与首页/我的消息同级
        self.assistant = AssistantPage(self.client)
        self.trades = TradesPage(self.client)
        # AI 管理：仅管理员可见的独立页面
        self.ai_manage = AISettingsPage(self.client)
        # 商品详情：独立页面，从商品卡片/小易进入时替换主内容区
        self.detail = DetailPage(self.client)
        # 发布商品：独立页面（不再用弹窗）
        self.publish = PublishPage(self.client, self.meta)
        self._legacy_profile_placeholder = QWidget()
        self.pages = [self.home, self.favorites, self.my_products, self.messages,
                      self._legacy_profile_placeholder, settings_scroll, self.assistant,
                      self.trades, self.ai_manage, self.detail, self.publish]
        for page in self.pages:
            self.stack.addWidget(page)

        self.home.product_clicked.connect(self.open_detail)
        self.home.favorite_clicked.connect(self.toggle_favorite)
        self.favorites.product_clicked.connect(self.open_detail)
        self.favorites.favorite_clicked.connect(self.toggle_favorite)
        self.my_products.product_clicked.connect(self.open_detail)
        self.my_products.publish_requested.connect(self.open_publish)
        self.messages.product_clicked.connect(self.open_detail)
        self.profile.product_clicked.connect(self.open_detail)
        self.profile.show_all_requested.connect(lambda: self.switch_page(PAGE_MINE))
        self.settings.display_mode_changed.connect(self._apply_display_mode)
        self.ai_manage.changed.connect(self._on_settings_changed)
        self.assistant.product_requested.connect(self.open_detail)
        self.trades.rating_changed.connect(self._refresh_profile)
        self.detail.changed.connect(self.refresh_all)
        self.detail.back_requested.connect(self._leave_detail)
        self.detail.loaded.connect(self._on_detail_loaded)
        self.publish.published.connect(self._on_product_published)
        self.publish.cancel_requested.connect(self._cancel_publish)

        self.signal_line = PageSignal(wrapper)
        layout.addWidget(self.stack)
        return wrapper

    # ------------------------------------------------------------------ 导航
    def switch_page(self, index: int):
        # 兼容旧入口：个人中心已移入设置 → 账号与隐私
        if index == PAGE_PROFILE:
            self.settings.show_section("account")
            index = PAGE_SETTINGS
        # 游客可以浏览商品详情页（但仍不能进入收藏/发布/消息/设置等）
        if self.is_guest and index not in (PAGE_HOME, PAGE_DETAIL):
            self.toast.show_text("游客模式仅支持浏览商品，登录后可使用该功能")
            return
        if index == PAGE_AI_ADMIN and not self.is_admin:
            self.toast.show_text("仅管理员可以进入 AI 管理")
            return
        if index != self.stack.currentIndex():
            self.signal_line.play()
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            if btn is None:
                continue
            btn.setChecked(i == index)
            btn.setProperty("active", i == index)
            repolish(btn)
        if index == PAGE_FAVORITES:
            self.favorites.reload()
        elif index == PAGE_MINE:
            self.my_products.reload()
        elif index == PAGE_MESSAGES:
            self.messages.reload()
        elif index == PAGE_TRADES:
            self.trades.reload()
        elif index == PAGE_SETTINGS:
            self.settings.reload()
            self._refresh_profile()
        elif index == PAGE_AI_ADMIN:
            self.ai_manage.reload()
        elif index == PAGE_ASSISTANT:
            self.assistant.input.setFocus()

    def _apply_display_mode(self, mode):
        if mode == "fullscreen":
            self.showFullScreen()
        else:
            self.showNormal()

    def _refresh_unread(self):
        """轮询未读消息数，更新左侧导航上的提醒。"""
        if self.is_guest or self._unread_busy:
            return
        self._unread_busy = True

        def ok(data):
            self._unread_busy = False
            self.unread = int(data.get("count") or 0)
            btn = self.nav_buttons[PAGE_MESSAGES]
            btn.setText(f"    我的消息  ● {self.unread}" if self.unread else "    我的消息")
            repolish(btn)

        def fail(code, message):
            self._unread_busy = False

        self.tasks.run(lambda: self.client.call("message.unread"), ok, fail)

    def _load_meta(self):
        def ok(data):
            self.meta = data
            self.publish.set_meta(data)
            ai_ready = bool(data.get("ai_ready"))
            self.statusBar().showMessage(
                f"已连接 {self.client.host}:{self.client.port} · "
                f"AI {'已启用' if ai_ready else '本地兜底'}")

        self.tasks.run(lambda: self.client.call("meta.info"), ok,
                       lambda c, m: self.statusBar().showMessage(m))

    def _refresh_profile(self):
        if self.is_guest:
            return

        def ok(data):
            user = data.get("user") or {}
            self.client.user = user
            self.profile.refresh(user, data.get("stats") or {}, self.meta.get("ai_ready", False))

        self.tasks.run(lambda: self.client.call("auth.me"), ok, lambda c, m: None)

    def _on_settings_changed(self):
        """AI 配置保存后刷新状态栏与个人中心上的状态文案。"""
        self._load_meta()
        self._refresh_profile()

    # ------------------------------------------------------------------ 搜索
    def _history_key(self):
        user = self.client.user or {}
        return str(user.get("username") or "guest")

    def _refresh_search_placeholder(self):
        """搜索框占位提示：从近期浏览记录的标签里随机选一个关键词。"""
        self.search.setPlaceholderText(make_placeholder(self._history_key()))

    def do_search(self):
        keyword = self.search.text().strip()
        self.switch_page(0)
        if not keyword:
            self.home.reset()
            return
        self.home.apply_search(keyword, semantic=False)

    def do_semantic_search(self):
        keyword = self.search.text().strip()
        if not keyword:
            self.toast.show_text("先在搜索框里描述你想找的东西")
            return
        self.switch_page(0)
        self.home.apply_search(keyword, semantic=True)

    # ------------------------------------------------------------------ 商品
    def open_detail(self, product_id: int):
        current = self.stack.currentIndex()
        if current != PAGE_DETAIL:
            self._detail_return_index = current
        self.detail.show_product(product_id)
        self.switch_page(PAGE_DETAIL)
        self._refresh_unread()

    def _leave_detail(self):
        target = self._detail_return_index
        if target == PAGE_DETAIL or not (0 <= target < self.stack.count()):
            target = PAGE_HOME
        self.switch_page(target)

    def _on_detail_loaded(self, product):
        # 详情成功加载后记入本机近期浏览，并随机换一个来自浏览标签的占位关键词
        if isinstance(product, dict) and product.get("title"):
            record_view(self._history_key(), product)
            self._refresh_search_placeholder()

    def open_publish(self):
        if self.is_guest:
            self.toast.show_text("游客模式仅支持浏览，登录后可发布商品")
            return
        if not self.meta.get("categories"):
            self.toast.show_text("正在读取分类，请稍候")
            return
        current = self.stack.currentIndex()
        if current != PAGE_PUBLISH:
            self._publish_return_index = current
        self.publish.prepare(self.meta)
        self.switch_page(PAGE_PUBLISH)
        self.publish.title_input.setFocus()

    def _cancel_publish(self):
        target = self._publish_return_index
        if target == PAGE_PUBLISH or not (0 <= target < self.stack.count()):
            target = PAGE_HOME
        self.publish.reset()
        self.switch_page(target)

    def _on_product_published(self, product_id):
        self.toast.show_text("发布成功，已上架")
        self.home.reload()
        self.my_products.reload()
        self._refresh_profile()
        target = self._publish_return_index
        if target == PAGE_PUBLISH or not (0 <= target < self.stack.count()):
            target = PAGE_HOME
        self.switch_page(target)

    def toggle_favorite(self, product_id: int, favorited: bool):
        if self.is_guest:
            self.toast.show_text("游客模式仅支持浏览，登录后可收藏商品")
            self.home.reload()
            return
        self.tasks.run(lambda: self.client.call("favorite.toggle", product_id=product_id),
                       lambda data: self._on_favorite(data, favorited),
                       lambda c, m: self.toast.show_text(m))

    def _on_favorite(self, data, wanted):
        on = bool(data.get("favorited"))
        if on != wanted:
            self.toast.show_text("收藏状态已同步")
        else:
            self.toast.show_text("已收藏" if on else "已取消收藏")
        if self.stack.currentIndex() == PAGE_FAVORITES:
            self.favorites.reload()
        self._refresh_profile()

    def refresh_all(self):
        self.home.reload()
        if self.stack.currentIndex() == PAGE_FAVORITES:
            self.favorites.reload()
        if self.stack.currentIndex() == PAGE_MINE:
            self.my_products.reload()
        if self.stack.currentIndex() == PAGE_MESSAGES:
            self.messages.reload()
        if self.stack.currentIndex() == PAGE_TRADES:
            self.trades.reload()
        self._refresh_profile()
        self._refresh_unread()

    def open_assistant(self):
        # 兼容旧入口：小易现在是左侧导航里的独立页面
        self.switch_page(PAGE_ASSISTANT)

    # ------------------------------------------------------------------ 退出
    def do_logout(self):
        if self.is_guest:
            self.client.token = None
            self.client.close()
            self.logged_out.emit()
            return

        def done(_):
            self.client.token = None
            self.client.close()
            self.logged_out.emit()

        self.tasks.run(lambda: self.client.call("auth.logout"), done, lambda c, m: done({}))

    def closeEvent(self, event):
        self.tasks.stop_all()
        self.client.close()
        super().closeEvent(event)
