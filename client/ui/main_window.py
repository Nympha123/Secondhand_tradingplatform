"""主窗口：顶部搜索栏 + 左侧导航 + 六个功能页面。"""
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QMainWindow, QPushButton,
                             QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from client.ui.dialogs import AssistantDialog, DetailDialog, PublishDialog
from client.ui.pages import (FavoritesPage, HomePage, MessagesPage, MyProductsPage,
                             ProfilePage, SettingsPage)
from client.ui.tasks import TaskRunner
from client.ui.theme import ACCENT, ACCENT_SOFT, MUTED, repolish
from client.ui.widgets import Toast, hdivider

NAV_ITEMS = ["首页", "我的收藏", "我的发布", "我的消息", "个人中心", "设置"]
PAGE_HOME, PAGE_FAVORITES, PAGE_MINE, PAGE_MESSAGES, PAGE_PROFILE, PAGE_SETTINGS = range(6)


class MainWindow(QMainWindow):
    logged_out = pyqtSignal()

    def __init__(self, client):
        super().__init__()
        self.client = client
        self.tasks = TaskRunner(self)
        self.meta = {"categories": [], "conditions": [], "ai_ready": False}
        self.pages = []
        self.nav_buttons = []
        self.unread = 0
        self._unread_busy = False

        self.setWindowTitle("校园易物 · 校园二手交易平台")
        self.resize(1320, 860)
        self.setMinimumSize(1120, 720)
        self._build()
        self._load_meta()
        self._refresh_profile()
        self.home.reload()
        self._refresh_unread()
        self._unread_timer = QTimer(self)
        self._unread_timer.timeout.connect(self._refresh_unread)
        self._unread_timer.start(15000)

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

    def _build_header(self) -> QWidget:
        header = QWidget()
        header.setObjectName("Header")
        header.setFixedHeight(68)
        layout = QHBoxLayout(header)
        layout.setContentsMargins(20, 12, 20, 12)
        layout.setSpacing(12)

        logo = QLabel("易")
        logo.setObjectName("LogoBadge")
        logo.setFixedSize(38, 38)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(logo)

        brand = QVBoxLayout()
        brand.setSpacing(0)
        name = QLabel("校园易物")
        name.setStyleSheet("font-size:12.5pt; font-weight:700;")
        sub = QLabel("Campus Trade")
        sub.setStyleSheet(f"color:{MUTED}; font-size:8pt;")
        brand.addWidget(name)
        brand.addWidget(sub)
        layout.addLayout(brand)
        layout.addSpacing(24)

        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索教材、数码、生活用品…（回车搜索）")
        self.search.setFixedHeight(38)
        self.search.setMinimumWidth(260)
        self.search.returnPressed.connect(self.do_search)
        layout.addWidget(self.search, 1)
        layout.addSpacing(4)

        search_btn = QPushButton("搜索")
        search_btn.setFixedHeight(38)
        search_btn.clicked.connect(self.do_search)
        layout.addWidget(search_btn)

        ai_btn = QPushButton("AI 语义搜索")
        ai_btn.setFixedHeight(38)
        ai_btn.setProperty("role", "ghost")
        ai_btn.setToolTip("用一句话描述需求，例如：三百以内能听歌的降噪耳机")
        ai_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ai_btn.clicked.connect(self.do_semantic_search)
        layout.addWidget(ai_btn)

        layout.addSpacing(10)
        publish = QPushButton("＋ 发布商品")
        publish.setFixedHeight(38)
        publish.setProperty("role", "primary")
        publish.setCursor(Qt.CursorShape.PointingHandCursor)
        publish.clicked.connect(self.open_publish)
        layout.addWidget(publish)

        self.avatar_btn = QPushButton("?")
        self.avatar_btn.setFixedSize(38, 38)
        self.avatar_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.avatar_btn.setStyleSheet(
            "QPushButton { background:#EEF0FF; color:#4F46E5; border:none; border-radius:19px;"
            "font-size:12pt; font-weight:700; }"
            "QPushButton:hover { background:#E0E4FF; }")
        self.avatar_btn.clicked.connect(lambda: self.switch_page(PAGE_PROFILE))
        layout.addWidget(self.avatar_btn)
        return header

    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(196)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 18, 14, 16)
        layout.setSpacing(6)

        user = self.client.user or {}
        nickname = user.get("nickname") or user.get("username") or "同学"
        who = QWidget()
        who_layout = QHBoxLayout(who)
        who_layout.setContentsMargins(6, 0, 6, 8)
        who_layout.setSpacing(10)
        initial = QLabel(nickname[0])
        initial.setFixedSize(38, 38)
        initial.setAlignment(Qt.AlignmentFlag.AlignCenter)
        initial.setStyleSheet("background:#EEF0FF; color:#4F46E5; border-radius:12px;"
                              "font-weight:700; font-size:13pt;")
        who_layout.addWidget(initial)
        text = QVBoxLayout()
        text.setSpacing(0)
        nick = QLabel(nickname)
        nick.setStyleSheet("font-weight:600; font-size:10pt;")
        handle = QLabel("@" + str(user.get("username", "")))
        handle.setStyleSheet(f"color:{MUTED}; font-size:8.5pt;")
        text.addWidget(nick)
        text.addWidget(handle)
        who_layout.addLayout(text)
        who_layout.addStretch(1)
        layout.addWidget(who)
        layout.addSpacing(6)

        for index, label in enumerate(NAV_ITEMS):
            btn = QPushButton(f"    {label}")
            btn.setProperty("role", "nav")
            btn.setProperty("active", index == 0)
            btn.setCheckable(True)
            btn.setChecked(index == 0)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(40)
            btn.clicked.connect(lambda _, i=index: self.switch_page(i))
            layout.addWidget(btn)
            self.nav_buttons.append(btn)

        layout.addStretch(1)
        layout.addWidget(hdivider())
        layout.addSpacing(6)

        ai = QPushButton("    AI 客服")
        ai.setProperty("role", "nav")
        ai.setFixedHeight(40)
        ai.setCursor(Qt.CursorShape.PointingHandCursor)
        ai.clicked.connect(self.open_assistant)
        layout.addWidget(ai)

        logout = QPushButton("    退出登录")
        logout.setProperty("role", "nav")
        logout.setFixedHeight(40)
        logout.setCursor(Qt.CursorShape.PointingHandCursor)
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
        profile_scroll = QScrollArea()
        profile_scroll.setWidgetResizable(True)
        profile_scroll.setWidget(self.profile)
        profile_scroll.setObjectName("ProfileScroll")
        self.settings = SettingsPage(self.client)
        self.pages = [self.home, self.favorites, self.my_products, self.messages,
                      profile_scroll, self.settings]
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
        self.settings.changed.connect(self._on_settings_changed)

        layout.addWidget(self.stack)
        return wrapper

    # ------------------------------------------------------------------ 导航
    def switch_page(self, index: int):
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setProperty("active", i == index)
            repolish(btn)
        if index == PAGE_FAVORITES:
            self.favorites.reload()
        elif index == PAGE_MINE:
            self.my_products.reload()
        elif index == PAGE_MESSAGES:
            self.messages.reload()
        elif index == PAGE_PROFILE:
            self._refresh_profile()
        elif index == PAGE_SETTINGS:
            self.settings.reload()

    def _refresh_unread(self):
        """轮询未读消息数，更新左侧导航上的提醒。"""
        if self._unread_busy:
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
            ai_ready = bool(data.get("ai_ready"))
            self.statusBar().showMessage(
                f"已连接 {self.client.host}:{self.client.port} · "
                f"AI {'已启用' if ai_ready else '本地兜底'}")
            self.profile.ai_status.setText(
                "AI 接口：已配置" if ai_ready else "AI 接口：未配置 Key，使用本地兜底")

        self.tasks.run(lambda: self.client.call("meta.info"), ok,
                       lambda c, m: self.statusBar().showMessage(m))

    def _refresh_profile(self):
        def ok(data):
            user = data.get("user") or {}
            self.profile.refresh(user, data.get("stats") or {}, self.meta.get("ai_ready", False))
            initial = (user.get("nickname") or user.get("username") or "?")[0]
            self.avatar_btn.setText(initial)

        self.tasks.run(lambda: self.client.call("auth.me"), ok, lambda c, m: None)

    def _on_settings_changed(self):
        """AI 配置保存后刷新状态栏与个人中心上的状态文案。"""
        self._load_meta()
        self._refresh_profile()

    # ------------------------------------------------------------------ 搜索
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
        dialog = DetailDialog(self.client, product_id, self)
        dialog.changed.connect(self.refresh_all)
        dialog.exec()
        self._refresh_unread()

    def open_publish(self):
        if not self.meta.get("categories"):
            self.toast.show_text("正在读取分类，请稍候")
            return
        dialog = PublishDialog(self.client, self.meta, self)
        if dialog.exec():
            self.toast.show_text("发布成功，已上架")
            self.home.reload()
            if self.stack.currentIndex() == PAGE_MINE:
                self.my_products.reload()
            self._refresh_profile()

    def toggle_favorite(self, product_id: int, favorited: bool):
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
        self._refresh_profile()
        self._refresh_unread()

    def open_assistant(self):
        dialog = AssistantDialog(self.client, parent=self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.show()

    # ------------------------------------------------------------------ 退出
    def do_logout(self):
        def done(_):
            self.client.token = None
            self.client.close()
            self.logged_out.emit()

        self.tasks.run(lambda: self.client.call("auth.logout"), done, lambda c, m: done({}))

    def closeEvent(self, event):
        self.tasks.stop_all()
        self.client.close()
        super().closeEvent(event)
