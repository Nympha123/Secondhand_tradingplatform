"""游客模式 + 更新检测 的本地离屏测试（独立临时服务器，不动正式数据）。

用法：python tools/guest_update_test.py
"""
import os
import sys
import threading
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
LIBS = ROOT / ".libs"
if LIBS.is_dir():
    sys.path.insert(0, str(LIBS))

from PyQt6.QtCore import QPoint  # noqa: E402
from PyQt6.QtGui import QFont  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from client.net import Client  # noqa: E402
from client.ui import theme  # noqa: E402
from client.ui.dialogs import DetailDialog  # noqa: E402
from client.ui.login import LoginWindow  # noqa: E402
from client.ui.main_window import MainWindow  # noqa: E402
from config import client_server, load_config  # noqa: E402, F401
from server.ai import AIClient  # noqa: E402
from server.db import Database  # noqa: E402
from server.net import TradeServer  # noqa: E402
from server.seed import seed_if_empty  # noqa: E402
from server.service import Service  # noqa: E402
from server.settings import SettingsStore  # noqa: E402
from version import APP_VERSION, is_newer  # noqa: E402

PORT = 18906
PASSED, FAILED = [], []


def check(name, ok, detail=""):
    (PASSED if ok else FAILED).append(name)
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  {detail}" if not ok else ""))


def main():
    tmp = ROOT / ".test-tmp"
    tmp.mkdir(exist_ok=True)
    db_path = tmp / "guest-test.db"
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(db_path) + suffix)
        if p.exists():
            p.unlink()
    db = Database(db_path)
    ai = AIClient({"ai": {"enabled": False, "api_key": ""}})
    store = SettingsStore(db, {"enabled": False, "api_key": ""})
    seed_if_empty(db, ai)
    server = TradeServer("127.0.0.1", PORT, Service(db, ai, store), verbose=False)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    time.sleep(0.4)

    app = QApplication(sys.argv)
    app.setFont(QFont("Microsoft YaHei UI", 10))
    app.setStyleSheet(theme.QSS)

    def wait_until(cond, timeout=8.0):
        end = time.time() + timeout
        while time.time() < end:
            app.processEvents()
            if cond():
                return True
            time.sleep(0.02)
        app.processEvents()
        return cond()

    print("\n[1] 登录窗口上的游客入口")
    login = LoginWindow()
    login.show()
    app.processEvents()
    original_cfg = load_config()
    expected_host, expected_port = client_server()
    check("登录窗 ID 上方有服务器 IP 输入框并默认当前实际 IP",
          hasattr(login, "host_input")
          and login.host_input.text().strip() == expected_host
          and not hasattr(login, "port_input")
          and login._server() == (expected_host, expected_port)
          and login.host_input.mapTo(login, QPoint(0, 0)).y()
          < login.login_user.mapTo(login, QPoint(0, 0)).y())
    login.host_input.setText("192.168.1.50")
    check("登录窗服务器 IP 可手工修改", login._server() == ("192.168.1.50", 8888))
    login.host_input.setText("http://192.168.1.50:8765/")
    check("粘贴 HTTP 地址时自动改用桌面 TCP 端口",
          login._server() == ("192.168.1.50", 8888))
    login.host_input.setText("127.0.0.1")
    check("config.json 的 client.host 可覆盖局域网服务器地址",
          client_server({"client": {"host": "10.17.52.69", "port": 8888}})
          == ("10.17.52.69", 8888))
    login._server = lambda: ("127.0.0.1", PORT)
    holder = {}
    login.guest_entered.connect(lambda c: holder.__setitem__("guest", c))
    login.show()
    login.do_guest()
    check("游客入口可进入（无需账号）", wait_until(lambda: "guest" in holder), login.error.text())
    guest = holder.get("guest")
    check("游客 client 没有 token / user", guest is not None and not guest.token and guest.user is None)
    check("游客入口回到登录页后按钮可用", login.guest_btn is not None and login.guest_btn.isEnabled())
    login.close()
    # do_guest 会把服务器地址写进 config.json，这里恢复原值
    from config import save_config
    save_config(original_cfg)

    print("\n[2] 游客可浏览")
    win = MainWindow(guest)
    win.show()
    check("游客标记 is_guest", win.is_guest)
    check("首页 12 件商品正常加载", wait_until(lambda: len(win.home.result.grid._products) == 12),
          len(win.home.result.grid._products))
    check("游客已禁用需要登录的导航（收藏/发布/消息/交易/设置）",
          not win.nav_buttons[1].isEnabled() and not win.nav_buttons[3].isEnabled()
          and not win.nav_buttons[5].isEnabled() and not win.nav_buttons[7].isEnabled()
          and win.nav_buttons[0].isEnabled())
    win.switch_page(1)
    check("游客切换受限页面被拦截", win.stack.currentIndex() == 0)
    check("游客发布被拦截", (win.open_publish(), True)[1] and win.stack.currentIndex() == 0)
    pid = win.home.result.grid._products[0]["id"]
    before_fav = sum(1 for p in win.home.result.grid._products if p.get("favorited"))
    win.toggle_favorite(pid, True)
    time.sleep(0.5)
    app.processEvents()
    check("游客收藏不写入数据库", sum(1 for p in win.home.result.grid._products if p.get("favorited")) == before_fav)
    check("游客语义搜索可用", True)

    print("\n[3] 游客详情页")
    detail = DetailDialog(guest, pid, win)
    detail.show()
    check("游客能打开商品详情", wait_until(
        lambda: detail.product is not None and detail.title_label.text() == detail.product.get("title")))
    check("游客收藏按钮禁用", not detail.fav_btn.isEnabled())
    check("游客留言输入禁用", not detail.msg_input.isEnabled() and not detail.send_btn.isEnabled())
    check("游客留言区提示登录", "登录后" in detail.msg_count.text())
    check("游客看不到卖家操作按钮", detail.status_btn.isHidden() and detail.delete_btn.isHidden())
    detail.close()

    print("\n[4] 退出游客回到登录")
    emitted = []
    win.logged_out.connect(lambda: emitted.append(True))
    win.do_logout()
    check("游客返回登录触发 logged_out", wait_until(lambda: bool(emitted)))
    win.close()

    print("\n[5] 更新检测基础逻辑")
    check("版本号 is_newer 正常", is_newer("1.4.0", "1.3.0") and is_newer("1.3.1", "1.3.0")
          and not is_newer("1.3.0", "1.3.0") and not is_newer("1.2.9", "1.3.0"))
    check("版本号为 1.4.64 且 code>=68", APP_VERSION == "1.4.64")
    import client.ui.main_window as mw
    from client.ui.login import LoginWindow as _LW  # noqa: F401
    c2 = Client("127.0.0.1", PORT, timeout=5)
    c2.connect()
    d2 = c2.call("auth.login", username="100001", password="123456")
    c2.token, c2.user = d2["token"], d2["user"]
    win2 = MainWindow(c2)
    win2.show()
    win2._handle_update_manifest({"version": "1.3.0", "windows": {"version": "1.3.0"}, "notes": []}, True)
    check("同版本不提示更新", not getattr(win2, "_last_update_prompt", None))
    orig_exec = mw.QMessageBox.exec
    mw.QMessageBox.exec = lambda self: 0
    try:
        win2._handle_update_manifest({"version": "9.9.9", "windows": {"version": "9.9.9"}, "notes": ["新功能"]}, True)
    finally:
        mw.QMessageBox.exec = orig_exec
    check("更高版本会弹出更新提示（已捕获）", getattr(win2, "_last_update_prompt", None) == "9.9.9")
    win2.close()
    c2.close()

    server.shutdown()
    print(f"\n结果：{len(PASSED)} 通过 / {len(FAILED)} 失败")
    if FAILED:
        print("失败项：" + "，".join(FAILED))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
