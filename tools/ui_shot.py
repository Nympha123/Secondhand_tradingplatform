"""离屏渲染界面截图，用于验收前自查视觉效果。

用法（先启动服务器）：
    set QT_QPA_PLATFORM=offscreen
    python tools/ui_shot.py
"""
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
LIBS = ROOT / ".libs"
if LIBS.is_dir():
    sys.path.insert(0, str(LIBS))

from PyQt6.QtGui import QFont  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from client.net import Client  # noqa: E402
from client.ui import theme  # noqa: E402
from client.ui.dialogs import AssistantDialog, DetailDialog, PublishDialog  # noqa: E402
from client.ui.login import LoginWindow  # noqa: E402
from client.ui.main_window import MainWindow  # noqa: E402

SHOTS = ROOT / "shots"
SHOTS.mkdir(exist_ok=True)


def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Microsoft YaHei UI", 10))
    app.setStyleSheet(theme.QSS)

    def wait(ms):
        end = time.time() + ms / 1000
        while time.time() < end:
            app.processEvents()
            time.sleep(0.01)

    # 1. 登录页
    login = LoginWindow()
    login.show()
    login.login_user.setText("100001")
    login.login_pass.setText("123456")
    wait(400)
    login.grab().save(str(SHOTS / "01_login.png"))

    # 2. 主窗口
    client = Client("127.0.0.1", 8888, timeout=10)
    client.connect()
    data = client.call("auth.login", username="100001", password="123456")
    client.token = data["token"]
    client.user = data["user"]
    login.close()

    win = MainWindow(client)
    win.show()
    wait(2200)
    win.grab().save(str(SHOTS / "02_home.png"))

    win.switch_page(3)
    wait(900)
    win.grab().save(str(SHOTS / "03_profile.png"))

    win.switch_page(1)
    wait(900)
    win.grab().save(str(SHOTS / "04_favorites.png"))

    win.switch_page(0)
    wait(200)
    win.search.setText("耳机")
    win.do_search()
    wait(1200)
    win.grab().save(str(SHOTS / "05_search.png"))

    # 3. 发布框
    publish = PublishDialog(client, win.meta, win)
    publish.title_input.setText("索尼 WH-1000XM4 头戴降噪耳机")
    publish.category_box.setCurrentText("数码电子")
    publish.price_box.setValue(680)
    publish.show()
    wait(400)
    publish.grab().save(str(SHOTS / "06_publish.png"))
    publish.close()

    # 4. 详情（挑一件别人发布的，买家视角才有留言入口）
    items = client.call("product.list", size=40)["items"]
    target = next((p for p in items if p["seller_nickname"] != "林小满"), items[0])
    detail = DetailDialog(client, target["id"], win)
    detail.show()
    wait(1200)
    detail.grab().save(str(SHOTS / "07_detail.png"))
    detail.close()

    # 5. AI 客服
    assistant = AssistantDialog(client, items[0])
    assistant.show()
    wait(300)
    assistant.ask("可以当面交易吗？")
    wait(1200)
    assistant.grab().save(str(SHOTS / "08_assistant.png"))
    assistant.close()

    # 6. 设置页：先截本地兜底状态，再接上 mock 模型截"已启用"状态
    win.switch_page(4)
    wait(1000)
    win.grab().save(str(SHOTS / "09_settings.png"))

    import threading
    from http.server import ThreadingHTTPServer
    from tools.ai_route_check import MockModel
    mock = ThreadingHTTPServer(("127.0.0.1", 18080), MockModel)
    threading.Thread(target=mock.serve_forever, daemon=True).start()
    page = win.settings
    page.chk_enabled.setChecked(True)
    page.base_edit.setText("http://127.0.0.1:18080/v1")
    page.model_edit.setText("mock-chat")
    page.key_edit.setText("sk-mock-123456")
    page.test_connection()
    wait(1200)
    page.save()
    wait(1500)
    win.grab().save(str(SHOTS / "10_settings_enabled.png"))

    # 还原成默认配置，避免截图脚本污染演示数据
    client.call("settings.save", enabled=False, clear_key=True,
                base_url="https://api.deepseek.com/v1", model="deepseek-chat", timeout=40)
    mock.shutdown()

    win.close()
    client.close()
    print("截图已保存到", SHOTS)


if __name__ == "__main__":
    main()
