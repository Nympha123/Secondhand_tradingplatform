"""登录 / 注册窗口。"""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QStackedWidget, QVBoxLayout, QWidget)

from client.net import Client
from client.ui.tasks import TaskRunner
from client.ui.theme import ACCENT, MUTED, repolish
from config import load_config, save_config

BRAND_QSS = """
#BrandPanel {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 #4F46E5, stop:0.55 #5B4BE8, stop:1 #7C3AED);
    border-top-left-radius: 12px; border-bottom-left-radius: 12px;
}
#BrandTitle { color: #FFFFFF; font-size: 26pt; font-weight: 700; }
#BrandSub   { color: rgba(255,255,255,0.82); font-size: 10.5pt; }
#BrandItem  { color: rgba(255,255,255,0.94); font-size: 10pt; }
#BrandDot   { color: rgba(255,255,255,0.55); font-size: 14pt; }
#LoginForm {
    background: #FFFFFF; border-top-right-radius: 12px; border-bottom-right-radius: 12px;
}
"""


class LoginWindow(QWidget):
    logged_in = pyqtSignal(object)
    guest_entered = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("校园易物 · 登录")
        self.setFixedSize(920, 566)
        self.client = None
        self.tasks = TaskRunner(self)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_brand())
        root.addWidget(self._build_form(), 1)
        self.setStyleSheet(BRAND_QSS)

        cfg = load_config()
        self.host_input.setText(str(cfg["server"].get("host", "127.0.0.1")))
        self.port_input.setText(str(cfg["server"].get("port", 8888)))

    # ------------------------------------------------------------------ 品牌区
    def _build_brand(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("BrandPanel")
        panel.setFixedWidth(392)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(44, 48, 44, 40)
        layout.setSpacing(10)

        logo = QLabel("易")
        logo.setFixedSize(56, 56)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet("background:rgba(255,255,255,0.18); color:#FFFFFF;"
                           "border-radius:16px; font-size:24pt; font-weight:700;")
        layout.addWidget(logo)
        layout.addSpacing(18)

        title = QLabel("校园易物")
        title.setObjectName("BrandTitle")
        layout.addWidget(title)

        sub = QLabel("Campus Trade · 校园二手交易平台")
        sub.setObjectName("BrandSub")
        layout.addWidget(sub)
        layout.addSpacing(20)

        for text in ("图形界面 + C/S 架构，Socket 长连接",
                     "SQLite 持久化，商品发布与检索",
                     "AI 生成描述 · 智能客服 · 语义搜索",
                     "收藏与站内留言，交易更省心"):
            row = QHBoxLayout()
            row.setSpacing(8)
            dot = QLabel("—")
            dot.setObjectName("BrandDot")
            item = QLabel(text)
            item.setObjectName("BrandItem")
            row.addWidget(dot)
            row.addWidget(item)
            row.addStretch(1)
            layout.addLayout(row)

        layout.addStretch(1)
        foot = QLabel("软件技术课程设计 · 2026")
        foot.setObjectName("BrandSub")
        layout.addWidget(foot)
        return panel

    # ------------------------------------------------------------------ 表单区
    def _build_form(self) -> QWidget:
        wrap = QWidget()
        wrap.setObjectName("LoginForm")
        outer = QVBoxLayout(wrap)
        outer.setContentsMargins(56, 40, 56, 32)
        outer.setSpacing(0)

        tabs = QHBoxLayout()
        tabs.setSpacing(24)
        self.tab_login = QPushButton("登录")
        self.tab_register = QPushButton("注册")
        for btn in (self.tab_login, self.tab_register):
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton { border:none; background:transparent; font-size:13pt;"
                "padding:4px 2px 8px 2px; color:#8A90A6; }"
                "QPushButton:checked { color:#1F2330; font-weight:700; }")
            tabs.addWidget(btn)
        tabs.addStretch(1)
        self.tab_login.setChecked(True)
        outer.addLayout(tabs)
        outer.addSpacing(10)

        welcome = QLabel("欢迎回来")
        welcome.setStyleSheet("font-size:19pt; font-weight:700; color:#1F2330;")
        outer.addWidget(welcome)
        sub = QLabel("登录后即可发布商品、收藏好物、给卖家留言")
        sub.setStyleSheet(f"color:{MUTED}; font-size:9.5pt;")
        outer.addWidget(sub)
        outer.addSpacing(18)

        self.error = QLabel("")
        self.error.setWordWrap(True)
        self.error.setStyleSheet("color:#D92D20; font-size:9pt; min-height:18px;")
        outer.addWidget(self.error)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_login_form())
        self.stack.addWidget(self._build_register_form())
        outer.addWidget(self.stack)
        outer.addStretch(1)

        server_row = QHBoxLayout()
        server_row.setSpacing(6)
        label = QLabel("服务器")
        label.setStyleSheet(f"color:{MUTED}; font-size:9pt;")
        self.host_input = QLineEdit("127.0.0.1")
        self.host_input.setFixedWidth(120)
        self.host_input.setPlaceholderText("IP")
        self.host_input.setStyleSheet("padding:5px 8px; font-size:9pt;")
        colon = QLabel(":")
        colon.setStyleSheet(f"color:{MUTED};")
        self.port_input = QLineEdit("8888")
        self.port_input.setFixedWidth(64)
        self.port_input.setPlaceholderText("端口")
        self.port_input.setStyleSheet("padding:5px 8px; font-size:9pt;")
        server_row.addWidget(label)
        server_row.addWidget(self.host_input)
        server_row.addWidget(colon)
        server_row.addWidget(self.port_input)
        server_row.addStretch(1)
        outer.addLayout(server_row)

        self.tab_login.clicked.connect(lambda: self._switch_tab(0))
        self.tab_register.clicked.connect(lambda: self._switch_tab(1))
        return wrap

    def _build_login_form(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(10)

        self.login_user = QLineEdit()
        self.login_user.setPlaceholderText("用户名")
        self.login_user.setMinimumHeight(38)
        self.login_pass = QLineEdit()
        self.login_pass.setPlaceholderText("密码")
        self.login_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.login_pass.setMinimumHeight(38)
        self.login_pass.returnPressed.connect(self.do_login)

        self.login_btn = QPushButton("登 录")
        self.login_btn.setProperty("role", "primary")
        self.login_btn.setMinimumHeight(40)
        self.login_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.login_btn.clicked.connect(self.do_login)

        layout.addWidget(self.login_user)
        layout.addWidget(self.login_pass)
        layout.addSpacing(6)
        layout.addWidget(self.login_btn)
        self.guest_btn = QPushButton("游客先逛逛（仅浏览）")
        self.guest_btn.setProperty("role", "ghost")
        self.guest_btn.setMinimumHeight(36)
        self.guest_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.guest_btn.setToolTip("无需账号即可浏览商品、筛选、搜索和看详情；收藏/发布/留言需要登录")
        self.guest_btn.clicked.connect(self.do_guest)
        layout.addWidget(self.guest_btn)
        layout.addSpacing(8)
        hint = QLabel("演示账号：alice / bob / carol，密码均为 123456")
        hint.setStyleSheet(f"color:{MUTED}; font-size:9pt;")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addStretch(1)
        return page

    def _build_register_form(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(8)

        self.reg_user = QLineEdit()
        self.reg_user.setPlaceholderText("用户名（3~20 位字母/数字/下划线）")
        self.reg_nick = QLineEdit()
        self.reg_nick.setPlaceholderText("昵称（同学怎么称呼你）")
        self.reg_pass = QLineEdit()
        self.reg_pass.setPlaceholderText("密码（至少 6 位）")
        self.reg_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.reg_pass2 = QLineEdit()
        self.reg_pass2.setPlaceholderText("确认密码")
        self.reg_pass2.setEchoMode(QLineEdit.EchoMode.Password)
        self.reg_pass2.returnPressed.connect(self.do_register)
        for field in (self.reg_user, self.reg_nick, self.reg_pass, self.reg_pass2):
            field.setMinimumHeight(36)
            layout.addWidget(field)

        self.reg_btn = QPushButton("注册并登录")
        self.reg_btn.setProperty("role", "primary")
        self.reg_btn.setMinimumHeight(40)
        self.reg_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reg_btn.clicked.connect(self.do_register)
        layout.addSpacing(2)
        layout.addWidget(self.reg_btn)
        layout.addStretch(1)
        return page

    # ------------------------------------------------------------------ 交互
    def _switch_tab(self, index: int):
        self.tab_login.setChecked(index == 0)
        self.tab_register.setChecked(index == 1)
        self.stack.setCurrentIndex(index)
        self.error.clear()
        repolish(self.tab_login)
        repolish(self.tab_register)

    def _set_busy(self, busy: bool, text: str = ""):
        for btn in (self.login_btn, self.reg_btn, self.guest_btn):
            btn.setEnabled(not busy)
        if text:
            self.login_btn.setText(text)
        else:
            self.login_btn.setText("登 录")
            self.reg_btn.setText("注册并登录")

    def _server(self):
        host = self.host_input.text().strip() or "127.0.0.1"
        try:
            port = int(self.port_input.text().strip() or 8888)
        except ValueError:
            raise ValueError("端口必须是数字")
        return host, port

    def _ensure_client(self) -> Client:
        host, port = self._server()
        if self.client is None or (self.client.host, self.client.port) != (host, port):
            if self.client is not None:
                self.client.close()
            self.client = Client(host, port)
        if not self.client.connected:
            self.client.connect()
        return self.client

    def do_login(self):
        username = self.login_user.text().strip()
        password = self.login_pass.text()
        if not username or not password:
            self.error.setText("请输入用户名和密码")
            return
        try:
            self._server()
        except ValueError as exc:
            self.error.setText(str(exc))
            return
        self.error.clear()
        self._set_busy(True, "登录中…")

        def work():
            client = self._ensure_client()
            data = client.call("auth.login", username=username, password=password)
            client.token = data["token"]
            client.user = data["user"]
            cfg = load_config()
            cfg["server"].update({"host": client.host, "port": client.port})
            save_config(cfg)
            return client

        self.tasks.run(work, self._on_login_ok, self._on_failed)

    def do_guest(self):
        """游客模式：只连接服务器、不登录，用来浏览商品/筛选/搜索/看详情。"""
        try:
            self._server()
        except ValueError as exc:
            self.error.setText(str(exc))
            return
        self.error.clear()
        self._set_busy(True, "连接中…")

        def work():
            client = self._ensure_client()
            client.token = ""
            client.user = None
            cfg = load_config()
            cfg["server"].update({"host": client.host, "port": client.port})
            save_config(cfg)
            return client

        self.tasks.run(work, self._on_guest_ok, self._on_failed)

    def _on_guest_ok(self, client):
        self._set_busy(False)
        self.guest_entered.emit(client)

    def do_register(self):
        username = self.reg_user.text().strip()
        nickname = self.reg_nick.text().strip() or username
        password = self.reg_pass.text()
        confirm = self.reg_pass2.text()
        if not username or not password:
            self.error.setText("用户名和密码不能为空")
            return
        if password != confirm:
            self.error.setText("两次输入的密码不一致")
            return
        try:
            self._server()
        except ValueError as exc:
            self.error.setText(str(exc))
            return
        self.error.clear()
        self._set_busy(True, "注册中…")

        def work():
            client = self._ensure_client()
            client.call("auth.register", username=username, password=password, nickname=nickname)
            data = client.call("auth.login", username=username, password=password)
            client.token = data["token"]
            client.user = data["user"]
            cfg = load_config()
            cfg["server"].update({"host": client.host, "port": client.port})
            save_config(cfg)
            return client

        self.tasks.run(work, self._on_login_ok, self._on_failed)

    def _on_login_ok(self, client):
        self._set_busy(False)
        self.login_pass.clear()
        self.logged_in.emit(client)

    def _on_failed(self, code: str, message: str):
        self._set_busy(False)
        self.error.setText(message)
        self.error.setStyleSheet("color:#D92D20; font-size:9pt; min-height:18px;")
