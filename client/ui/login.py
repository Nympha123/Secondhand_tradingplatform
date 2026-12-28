"""登录 / 注册窗口。"""
from urllib.parse import urlsplit

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                             QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from client.net import Client
from client.ui.tasks import TaskRunner
from client.ui.theme import ACCENT, MUTED, SIGNAL, repolish
from config import FIXED_SERVER_HOST, FIXED_SERVER_PORT, client_server, load_config, save_config

from client.ui.visual import ActionButton, CampusPanel


class LoginWindow(QWidget):
    logged_in = pyqtSignal(object)
    guest_entered = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("校园易物 · 登录")
        self.setFixedSize(1010, 640)
        self.client = None
        self.tasks = TaskRunner(self)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(CampusPanel())
        root.addWidget(self._build_form(), 1)


        self.login_user.setFocus()
        QTimer.singleShot(0, self._place_form_version)

    def _place_form_version(self):
        """把版本号+黄线绝对定位到白色表单区右下角（比原先再靠右、靠下）。"""
        label = getattr(self, "version_label", None)
        bar = getattr(self, "version_bar", None)
        wrap = getattr(self, "_form_wrap", None)
        if label is None or bar is None or wrap is None:
            return
        label.adjustSize()
        bar_bottom = wrap.height() - 16
        bar.move(wrap.width() - 22 - bar.width(), bar_bottom - bar.height())
        label.move(bar.x() - 7 - label.width(),
                   bar_bottom - label.height() + (bar.height() - label.height()) // 2)
        label.raise_()
        bar.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_form_version()

    # ------------------------------------------------------------------ 表单区
    def _build_form(self) -> QWidget:
        wrap = QWidget()
        wrap.setObjectName("LoginForm")
        self._form_wrap = wrap
        outer = QVBoxLayout(wrap)
        outer.setContentsMargins(46, 47, 46, 36)
        outer.setSpacing(0)

        tabs = QHBoxLayout()
        tabs.setSpacing(24)
        self.tab_login = QPushButton("登录")
        self.tab_register = QPushButton("注册")
        for btn in (self.tab_login, self.tab_register):
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("role", "tab")
            tabs.addWidget(btn)
        tabs.addStretch(1)
        self.tab_login.setChecked(True)
        outer.addLayout(tabs)
        outer.addSpacing(29)

        self.welcome = welcome = QLabel("欢迎回来")
        welcome.setStyleSheet("font-size:23pt; font-weight:700; color:#181B1D;")
        outer.addWidget(welcome)
        outer.addSpacing(18)

        self.error = QLabel("")
        self.error.setWordWrap(True)
        self.error.setStyleSheet("color:#AA2630; font-size:10pt; min-height:18px;")
        outer.addWidget(self.error)

        server_row = QHBoxLayout()
        server_row.setSpacing(8)
        server_label = QLabel("服务器 IP")
        server_label.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        server_label.setFixedWidth(58)
        self.host_input = QLineEdit(client_server()[0])
        self.host_input.setPlaceholderText("如 192.168.151.183")
        self.host_input.setAccessibleName("服务器 IP")
        self.host_input.setClearButtonEnabled(True)
        self.host_input.setMinimumHeight(40)
        server_row.addWidget(server_label)
        server_row.addWidget(self.host_input, 1)
        outer.addLayout(server_row)
        outer.addSpacing(8)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_login_form())
        self.stack.addWidget(self._build_register_form())
        outer.addWidget(self.stack)
        outer.addStretch(1)

        # 白色表单区右下角：版本号 + 黄色竖线；不放进布局，单独绝对定位到更靠右下的位置
        from version import APP_VERSION
        self.version_label = QLabel(f"V {APP_VERSION}", wrap)
        self.version_label.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        self.version_label.setAccessibleName(f"客户端版本 V {APP_VERSION}")
        self.version_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.version_bar = QFrame(wrap)
        self.version_bar.setFixedSize(2, 15)
        self.version_bar.setStyleSheet(f"background:{SIGNAL}; border:none;")

        self.tab_login.clicked.connect(lambda: self._switch_tab(0))
        self.tab_register.clicked.connect(lambda: self._switch_tab(1))
        return wrap

    def _build_login_form(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(10)

        self.login_user = QLineEdit()
        self.login_user.setPlaceholderText("数字 ID")
        self.login_user.setMinimumHeight(44)
        self.login_pass = QLineEdit()
        self.login_pass.setPlaceholderText("密码")
        self.login_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.login_pass.setMinimumHeight(44)
        self.login_pass.returnPressed.connect(self.do_login)

        self.login_btn = ActionButton("登 录")
        self.login_btn.setMinimumHeight(46)
        self.login_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.login_btn.clicked.connect(self.do_login)

        layout.addWidget(self.login_user)
        layout.addWidget(self.login_pass)
        layout.addSpacing(6)
        layout.addWidget(self.login_btn)
        self.guest_btn = QPushButton("游客")
        self.guest_btn.setProperty("role", "ghost")
        self.guest_btn.setMinimumHeight(36)
        self.guest_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.guest_btn.setToolTip("无需账号即可浏览商品、筛选、搜索和看详情；收藏/发布/留言需要登录")
        self.guest_btn.clicked.connect(self.do_guest)
        layout.addWidget(self.guest_btn)
        layout.addStretch(1)
        return page

    def _build_register_form(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(8)

        self.reg_nick = QLineEdit()
        self.reg_nick.setPlaceholderText("昵称")
        self.reg_pass = QLineEdit()
        self.reg_pass.setPlaceholderText("密码")
        self.reg_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.reg_pass2 = QLineEdit()
        self.reg_pass2.setPlaceholderText("确认密码")
        self.reg_pass2.setEchoMode(QLineEdit.EchoMode.Password)
        self.reg_pass2.returnPressed.connect(self.do_register)
        for field in (self.reg_nick, self.reg_pass, self.reg_pass2):
            field.setMinimumHeight(36)
            layout.addWidget(field)

        self.reg_btn = ActionButton("注册并登录")
        self.reg_btn.setMinimumHeight(46)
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
        self.welcome.setText("创建账号" if index else "欢迎回来")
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
        raw = self.host_input.text().strip() if hasattr(self, "host_input") else ""
        if not raw:
            raw = FIXED_SERVER_HOST
        text = raw if "://" in raw else "http://" + raw
        try:
            parsed = urlsplit(text)
            host = parsed.hostname
            port = parsed.port
        except ValueError:
            raise ValueError("服务器 IP 格式不正确，例如 192.168.151.183")
        if not host:
            raise ValueError("请输入服务器 IP，例如 192.168.151.183")
        # 桌面端走 TCP 8888；粘贴了 HTTP 地址（8765）时自动改用桌面端口
        if not port or port == 8765:
            port = FIXED_SERVER_PORT
        return host, int(port)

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
            self.error.setText("请输入数字 ID 和密码")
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
            cfg.setdefault("client", {}).update({"host": client.host, "port": client.port})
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
            cfg.setdefault("client", {}).update({"host": client.host, "port": client.port})
            save_config(cfg)
            return client

        self.tasks.run(work, self._on_guest_ok, self._on_failed)

    def _on_guest_ok(self, client):
        self._set_busy(False)
        self.guest_entered.emit(client)

    def do_register(self):
        """注册只需昵称 + 密码；数字 ID 由服务器自动分配并用于之后登录。"""
        nickname = self.reg_nick.text().strip()
        password = self.reg_pass.text()
        confirm = self.reg_pass2.text()
        if not nickname or not password:
            self.error.setText("请输入昵称和密码")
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
            created = client.call("auth.register", password=password, nickname=nickname)
            assigned_id = created["user"]["username"]
            data = client.call("auth.login", username=assigned_id, password=password)
            client.token = data["token"]
            client.user = data["user"]
            client.assigned_id = assigned_id
            cfg = load_config()
            cfg["server"].update({"host": client.host, "port": client.port})
            cfg.setdefault("client", {}).update({"host": client.host, "port": client.port})
            save_config(cfg)
            return client

        self.tasks.run(work, self._on_login_ok, self._on_failed)

    def _on_login_ok(self, client):
        self._set_busy(False)
        assigned_id = getattr(client, "assigned_id", "")
        if assigned_id:
            client.assigned_id = ""
            self.login_user.setText(assigned_id)
            QMessageBox.information(self, "注册成功", f"你的数字 ID：{assigned_id}")
        self.login_pass.clear()
        self.logged_in.emit(client)

    def _on_failed(self, code: str, message: str):
        self._set_busy(False)
        self.error.setText(message)
        self.error.setStyleSheet("color:#AA2630; font-size:10pt; min-height:18px;")
