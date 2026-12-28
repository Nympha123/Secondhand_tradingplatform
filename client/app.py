"""客户端入口：python -m client.app"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# 依赖被解压到项目内的 .libs（见 tools/bootstrap_deps.py）
LIBS = ROOT / ".libs"
if LIBS.is_dir() and str(LIBS) not in sys.path:
    sys.path.insert(0, str(LIBS))

from PyQt6.QtGui import QFont, QIcon  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from client.ui.visual import Arrival, reduced
from client.ui import theme  # noqa: E402
from client.ui.login import LoginWindow  # noqa: E402
from client.ui.main_window import MainWindow, start_startup_update_check  # noqa: E402
from config import load_config  # noqa: E402

APP_ICON = ROOT / "client" / "ui" / "app_icon.png"


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("校园易物")
    app.setApplicationDisplayName("校园易物 · 校园二手交易平台")
    app.setFont(QFont("Microsoft YaHei UI", 10))
    app.setStyleSheet(theme.style_sheet((load_config().get("client") or {}).get("theme", "day")))

    app.setWindowIcon(QIcon(str(APP_ICON)))
    login = LoginWindow()
    windows = {}

    def on_login(client):
        window = MainWindow(client)
        window.logged_out.connect(lambda: on_logout(window))
        window.show()
        if str((load_config().get("client") or {}).get("display_mode") or "window") == "fullscreen":
            window.showFullScreen()
        login.hide()
        windows["main"] = window

    def on_logout(window):
        windows.pop("main", None)
        window.deleteLater()
        login.show()
        login.raise_()
        login.activateWindow()

    login.logged_in.connect(on_login)
    login.guest_entered.connect(on_login)
    login.show()
    if not reduced():
        intro = Arrival(login)
        intro.start()
    # 每次程序启动只自动检测一次更新；有更高版本时弹一次窗口
    start_startup_update_check(login)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
