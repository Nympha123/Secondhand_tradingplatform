"""演示用截图（离屏）：收藏、留言、AI 生成描述、AI 客服、设置、个人中心。

不修改 AI 设置、不发布新商品；会给 bob 的商品点一次收藏并留一条演示留言。
用法： python tools/demo_shots.py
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
from client.ui.main_window import MainWindow  # noqa: E402

OUT = ROOT / "docs" / "demo"
OUT.mkdir(parents=True, exist_ok=True)


def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Microsoft YaHei UI", 10))
    app.setStyleSheet(theme.QSS)

    def wait(ms):
        end = time.time() + ms / 1000
        while time.time() < end:
            app.processEvents()
            time.sleep(0.01)

    def wait_until(cond, timeout=60.0):
        end = time.time() + timeout
        while time.time() < end:
            app.processEvents()
            if cond():
                return True
            time.sleep(0.02)
        app.processEvents()
        return cond()

    client = Client("127.0.0.1", 8888, timeout=30)
    client.connect()
    data = client.call("auth.login", username="100001", password="123456")
    client.token = data["token"]
    client.user = data["user"]

    win = MainWindow(client)
    win.show()
    wait(2200)

    # --- 1. bob 的商品详情（买家视角）
    items = client.call("product.list", size=40)["items"]
    target = next((p for p in items if "罗技" in p["title"]), items[0])
    detail = DetailDialog(client, target["id"], win)
    detail.show()
    wait(1500)
    detail.grab().save(str(OUT / "06_detail_buyer.png"))

    # --- 2. 收藏
    detail.toggle_favorite()
    wait(1200)
    detail.grab().save(str(OUT / "07_detail_favorited.png"))

    # --- 3. 留言（会写入一条演示留言）
    detail.msg_input.setText("这个鼠标还在吗？可以小刀吗？我明天下午有空。")
    detail.send_message()
    wait_until(lambda: detail.msg_count.text() != "0 条", 10)
    wait(600)
    detail.grab().save(str(OUT / "08_detail_message.png"))
    detail.close()
    wait(300)

    # --- 4. 发布对话框 + AI 生成描述（只生成，不发布）
    publish = PublishDialog(client, win.meta, win)
    publish.title_input.setText("索尼 WH-1000XM4 头戴降噪耳机")
    publish.category_box.setCurrentText("数码电子")
    publish.condition_box.setCurrentText("九成新")
    publish.price_box.setValue(680)
    publish.tags_input.setText("耳机,降噪,索尼")
    publish.show()
    wait(400)
    publish.grab().save(str(OUT / "09_publish_dialog.png"))
    publish.generate_description()
    ok = wait_until(lambda: len(publish.desc_input.toPlainText()) > 20, 60)
    wait(500)
    print("AI describe ok:", ok, "| hint:", publish.ai_hint.text())
    print("description:", publish.desc_input.toPlainText()[:200].replace("\n", " "))
    publish.grab().save(str(OUT / "10_publish_ai.png"))
    publish.close()

    # --- 5. AI 客服
    assistant = AssistantDialog(client, target)
    assistant.show()
    wait(400)
    assistant.ask("这个鼠标成色怎么样？可以当面交易吗？")
    wait_until(lambda: assistant.chat_layout.count() >= 4, 60)
    wait(600)
    print("assistant suggestions:", [b.text() for b in assistant._suggestion_buttons])
    assistant.grab().save(str(OUT / "11_assistant.png"))
    assistant.close()

    # --- 6. 我的收藏页
    win.switch_page(1)
    wait(1200)
    win.grab().save(str(OUT / "12_favorites_page.png"))

    # --- 7. 设置页（只读查看）
    win.switch_page(4)
    wait(1200)
    print("settings page message:", win.settings.message.text())
    win.grab().save(str(OUT / "13_settings.png"))

    # --- 8. 个人中心
    win.switch_page(3)
    wait(1200)
    win.grab().save(str(OUT / "14_profile.png"))

    win.close()
    client.close()
    print("saved to", OUT)


if __name__ == "__main__":
    main()
