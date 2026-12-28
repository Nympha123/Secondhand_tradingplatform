"""主窗口：顶部搜索栏 + 左侧导航 + 六个功能页面。"""
import json
import os
import urllib.request
from pathlib import Path

from PyQt6.QtCore import Qt, QSize, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QDesktopServices, QIcon, QPainter, QPainterPath, QPixmap
from PyQt6.QtWidgets import (QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QLineEdit,
                             QMainWindow, QMessageBox, QPushButton, QScrollArea, QStackedWidget,
                             QVBoxLayout, QWidget)

from client.ui.dialogs import AssistantDialog, DetailDialog, PublishDialog
from client.ui.pages import (FavoritesPage, HomePage, MessagesPage, MyProductsPage,
                             ProfilePage, SettingsPage)
from client.ui.tasks import TaskRunner
from client.ui.theme import ACCENT, ACCENT_SOFT, MUTED, repolish
from client.ui.visual import ActionButton, DotField, symbol, button_icon, brand_mark, PageSignal
from client.ui.widgets import Toast, hdivider

NAV_ITEMS = ["首页", "我的收藏", "我的发布", "我的消息", "个人中心", "设置"]
APP_ICON_FILE = Path(__file__).with_name("app_icon.png")


def circular_app_icon(size: int) -> QPixmap:
    """把程序图标裁成圆形，用于底部悬浮的小易入口。"""
    src = QPixmap(str(APP_ICON_FILE))
    if src.isNull():
        return QPixmap()
    scaled = src.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                        Qt.TransformationMode.SmoothTransformation)
    x = max(0, (scaled.width() - size) // 2)
    y = max(0, (scaled.height() - size) // 2)
    out = QPixmap(size, size)
    out.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addEllipse(0, 0, size, size)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, scaled, x, y, size, size)
    painter.end()
    return out
PAGE_HOME, PAGE_FAVORITES, PAGE_MINE, PAGE_MESSAGES, PAGE_PROFILE, PAGE_SETTINGS = range(6)


class MainWindow(QMainWindow):
    logged_out = pyqtSignal()

    def __init__(self, client):
        super().__init__()
        self.client = client
        self.is_guest = not bool(getattr(client, "token", None))
        self.tasks = TaskRunner(self)
        self.meta = {"categories": [], "conditions": [], "ai_ready": False}
        self.pages = []
        self.nav_buttons = []
        self.unread = 0
        self._unread_busy = False

        from version import APP_VERSION
        self._update_checked = False
        self.setWindowTitle(f"校园易物 · 校园二手交易平台 v{APP_VERSION}")
        space = self.screen().availableGeometry()
        self.setMinimumSize(1000, 610)
        self.resize(min(1320, space.width()-24), min(860, space.height()-56))
        self._build()
        self._load_meta()
        self._refresh_profile()
        self.home.reload()
        self._refresh_unread()
        self._unread_timer = QTimer(self)
        self._unread_timer.timeout.connect(self._refresh_unread)
        self._unread_timer.start(15000)
        # 启动后自动检查云端更新清单（失败时静默，不影响本地版使用）
        QTimer.singleShot(2500, lambda: self.check_for_updates(False))

    # ------------------------------------------------------------ 版本更新
    def check_for_updates(self, manual: bool = False):
        """读取云端 latest.json 并对比当前客户端版本；manual=True 时给出反馈。"""
        if self._update_checked and not manual:
            return
        self._update_checked = True
        from version import APP_VERSION, UPDATE_MANIFEST_URL
        url = os.environ.get("CT_UPDATE_URL") or UPDATE_MANIFEST_URL

        def fetch():
            req = urllib.request.Request(
                url, headers={"User-Agent": f"CampusTradeDesktop/{APP_VERSION}"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                return json.loads(resp.read().decode("utf-8"))

        self.tasks.run(fetch,
                       lambda data: self._handle_update_manifest(data, manual),
                       lambda code, message: (self.toast.show_text(
                           "检查更新失败，本地版仍可正常使用") if manual else None))

    def _handle_update_manifest(self, data, manual=False):
        from version import APP_VERSION, is_newer
        info = (data or {}).get("windows") or {}
        latest = str(info.get("version") or (data or {}).get("version") or "")
        if not latest:
            if manual:
                self.toast.show_text("更新清单格式异常")
            return
        if not is_newer(latest, APP_VERSION):
            if manual:
                self.toast.show_text(f"当前已是最新版本 v{APP_VERSION}")
            return
        notes = data.get("notes") or []
        self._last_update_prompt = latest
        text = "\n".join("• " + str(n) for n in notes)
        box = QMessageBox(self)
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
                self.toast.show_text("已在浏览器打开下载页")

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
        # 极简点线动画背景：铺在整个主窗口纯色底（#F3F4F1）上、卡片与文字下方
        self.dot_field = DotField(central)

        # 小易 AI 客服悬浮入口：程序图标圆形裁切，右下角悬浮
        self.assistant_fab = QPushButton(central)
        self.assistant_fab.setFixedSize(60, 60)
        self.assistant_fab.setIcon(QIcon(circular_app_icon(60)))
        self.assistant_fab.setIconSize(QSize(60, 60))
        self.assistant_fab.setCursor(Qt.CursorShape.PointingHandCursor)
        self.assistant_fab.setToolTip("小易 · AI 客服")
        self.assistant_fab.setAccessibleName("打开小易 AI 客服")
        self.assistant_fab.setStyleSheet(
            "QPushButton {background:transparent;border:none;padding:0;}"
            "QPushButton:hover {border:2px solid #E3C800;border-radius:31px;}")
        shadow = QGraphicsDropShadowEffect(self.assistant_fab)
        shadow.setBlurRadius(22)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(20, 24, 22, 60))
        self.assistant_fab.setGraphicsEffect(shadow)
        self.assistant_fab.clicked.connect(self.open_assistant)
        self.assistant_fab.show()
        self._place_assistant_fab()

    def _place_assistant_fab(self):
        fab = getattr(self, "assistant_fab", None)
        central = self.centralWidget()
        if fab is None or central is None:
            return
        margin = 24
        fab.move(central.width() - fab.width() - margin,
                 central.height() - fab.height() - margin)
        fab.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_assistant_fab()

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

        self.search = QLineEdit()
        self.search.setAccessibleName("搜索商品")
        self.search.setPlaceholderText("搜索教材、数码、生活用品…（回车搜索）")
        self.search.setFixedHeight(38)
        self.search.setMinimumWidth(180)
        self.search.addAction(QIcon(symbol("search")), QLineEdit.ActionPosition.LeadingPosition)
        self.search.returnPressed.connect(self.do_search)
        layout.addWidget(self.search, 1)
        layout.addSpacing(4)

        search_btn = QPushButton("搜索")
        search_btn.setFixedHeight(38)
        search_btn.clicked.connect(self.do_search)
        layout.addWidget(search_btn)

        ai_btn = QPushButton("AI 语义搜索")
        button_icon(ai_btn,"ai")
        ai_btn.setFixedHeight(38)
        ai_btn.setProperty("role", "ghost")
        ai_btn.setToolTip("用一句话描述需求，例如：三百以内能听歌的降噪耳机")
        ai_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ai_btn.clicked.connect(self.do_semantic_search)
        layout.addWidget(ai_btn)

        layout.addSpacing(10)
        publish = ActionButton("＋ 发布商品")
        publish.setFixedHeight(38)
        publish.setCursor(Qt.CursorShape.PointingHandCursor)
        publish.clicked.connect(self.open_publish)
        if self.is_guest:
            publish.setEnabled(False)
            publish.setToolTip("游客模式仅支持浏览，登录后可发布商品")
        layout.addWidget(publish)

        self.avatar_btn = QPushButton("?")
        self.avatar_btn.setFixedSize(40, 40)
        self.avatar_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.avatar_btn.setProperty("role", "avatar")
        self.avatar_btn.setAccessibleName("个人中心")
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

        for index, label in enumerate(NAV_ITEMS):
            btn = QPushButton(f"    {label}")
            btn.setProperty("role", "nav")
            btn.setProperty("active", index == 0)
            btn.setCheckable(True)
            btn.setChecked(index == 0)
            button_icon(btn, label)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(44)
            btn.clicked.connect(lambda _, i=index: self.switch_page(i))
            layout.addWidget(btn)
            self.nav_buttons.append(btn)
            if self.is_guest and index != PAGE_HOME:
                btn.setEnabled(False)
                btn.setToolTip("游客模式仅支持浏览，登录后可使用该功能")

        layout.addStretch(1)
        layout.addWidget(hdivider())
        layout.addSpacing(6)

        update = QPushButton("    检查更新")
        update.setProperty("role", "nav")
        update.setFixedHeight(40)
        update.setCursor(Qt.CursorShape.PointingHandCursor)
        update.clicked.connect(lambda: self.check_for_updates(True))
        layout.addWidget(update)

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
        profile_scroll = QScrollArea()
        profile_scroll.setWidgetResizable(True)
        profile_scroll.setWidget(self.profile)
        profile_scroll.setObjectName("ProfileScroll")
        self.settings = SettingsPage(self.client)
        settings_scroll = QScrollArea()
        settings_scroll.setWidgetResizable(True)
        settings_scroll.setWidget(self.settings)
        self.pages = [self.home, self.favorites, self.my_products, self.messages,
                      profile_scroll, settings_scroll]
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

        self.signal_line = PageSignal(wrapper)
        layout.addWidget(self.stack)
        return wrapper

    # ------------------------------------------------------------------ 导航
    def switch_page(self, index: int):
        if self.is_guest and index != PAGE_HOME:
            self.toast.show_text("游客模式仅支持浏览商品，登录后可使用该功能")
            return
        if index != self.stack.currentIndex():
            self.signal_line.play()
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setChecked(i == index)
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
        if self.is_guest:
            self.toast.show_text("游客模式仅支持浏览，登录后可发布商品")
            return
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
        self._refresh_profile()
        self._refresh_unread()

    def open_assistant(self):
        if self.is_guest:
            self.toast.show_text("游客模式仅支持浏览，登录后可以找小易咨询")
            return
        dialog = AssistantDialog(self.client, parent=self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.show()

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
