"""登录 / 注册窗口。"""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                             QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from client.net import Client
from client.ui.tasks import TaskRunner
from client.ui.theme import ACCENT, MUTED, SIGNAL, repolish
from config import load_config, save_config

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


        cfg = load_config()
        self.login_user.setFocus()
        self.host_input.setText(str(cfg["server"].get("host", "127.0.0.1")))
        self.port_input.setText(str(cfg["server"].get("port", 8888)))

    # ------------------------------------------------------------------ 表单区
    def _build_form(self) -> QWidget:
        wrap = QWidget()
        wrap.setObjectName("LoginForm")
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

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_login_form())
        self.stack.addWidget(self._build_register_form())
        outer.addWidget(self.stack)
        outer.addStretch(1)

        server_row = QHBoxLayout()
        server_row.setSpacing(6)
        label = QLabel("服务器")
        label.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        self.host_input = QLineEdit("127.0.0.1")
        self.host_input.setAccessibleName("服务器地址")
        self.host_input.setFixedWidth(120)
        self.host_input.setPlaceholderText("IP")
        self.host_input.setStyleSheet("padding:5px 8px; font-size:10pt;")
        colon = QLabel(":")
        colon.setStyleSheet(f"color:{MUTED};")
        self.port_input = QLineEdit("8888")
        self.port_input.setAccessibleName("服务器端口")
        self.port_input.setFixedWidth(64)
        self.port_input.setPlaceholderText("端口")
        self.port_input.setStyleSheet("padding:5px 8px; font-size:10pt;")
        server_row.addWidget(label)
        server_row.addWidget(self.host_input)
        server_row.addWidget(colon)
        server_row.addWidget(self.port_input)
        server_row.addStretch(1)
        # 白色表单区右下角：版本号 + 黄色竖线
        from version import APP_VERSION
        version = QLabel(f"V {APP_VERSION}")
        version.setStyleSheet(f"color:{MUTED}; font-size:10pt;")
        version.setAccessibleName(f"客户端版本 V {APP_VERSION}")
        server_row.addWidget(version)
        version_bar = QFrame()
        version_bar.setFixedSize(2, 15)
        version_bar.setStyleSheet(f"background:{SIGNAL}; border:none;")
        server_row.addWidget(version_bar, 0, Qt.AlignmentFlag.AlignVCenter)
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
