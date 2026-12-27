"""V1.1 新界面截图（离屏，临时库，不影响正式数据）。"""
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

from PyQt6.QtCore import Qt, QBuffer, QByteArray  # noqa: E402
from PyQt6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter  # noqa: E402
from PyQt6.QtWidgets import QApplication, QFileDialog  # noqa: E402

from client.net import Client  # noqa: E402
from client.ui import theme  # noqa: E402
from client.ui.dialogs import DetailDialog, PublishDialog  # noqa: E402
from client.ui.main_window import MainWindow  # noqa: E402
from server.ai import AIClient  # noqa: E402
from server.db import Database  # noqa: E402
from server.net import TradeServer  # noqa: E402
from server.seed import seed_if_empty  # noqa: E402
from server.service import Service  # noqa: E402
from server.settings import SettingsStore  # noqa: E402

PORT = 18904
OUT = ROOT / "docs" / "demo"


def make_cover(path: Path, title: str, c1: str, c2: str, mark: str):
    img = QImage(800, 560, QImage.Format.Format_RGB32)
    p = QPainter(img)
    g = QLinearGradient(0, 0, 800, 560)
    g.setColorAt(0, QColor(c1))
    g.setColorAt(1, QColor(c2))
    p.fillRect(img.rect(), g)
    p.setPen(QColor(255, 255, 255))
    f = QFont("Microsoft YaHei UI")
    f.setPixelSize(180)
    f.setBold(True)
    p.setFont(f)
    p.drawText(img.rect(), Qt.AlignmentFlag.AlignCenter, mark)
    p.end()
    img.save(str(path), "JPEG", 88)


def main():
    tmp = ROOT / ".test-tmp"
    tmp.mkdir(exist_ok=True)
    db_path = tmp / "v11-shots.db"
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

    def wait(ms):
        end = time.time() + ms / 1000
        while time.time() < end:
            app.processEvents()
            time.sleep(0.01)

    def wait_until(cond, timeout=8.0):
        end = time.time() + timeout
        while time.time() < end:
            app.processEvents()
            if cond():
                return True
            time.sleep(0.02)
        app.processEvents()
        return cond()

    client = Client("127.0.0.1", PORT, timeout=10)
    client.connect()
    d = client.call("auth.login", username="100001", password="123456")
    client.token = d["token"]
    client.user = d["user"]
    win = MainWindow(client)
    win.show()
    wait(1800)

    img1 = tmp / "demo_headphone.jpg"
    img2 = tmp / "demo_lamp.jpg"
    make_cover(img1, "headphone", "#4F46E5", "#9333EA", "耳")
    make_cover(img2, "lamp", "#F59E0B", "#EF4444", "灯")

    created = []
    for path, title, cat, price, tags in (
            (img1, "索尼 WH-1000XM4 头戴降噪耳机", "数码电子", 598, "耳机,降噪,索尼"),
            (img2, "小米台灯 Pro 护眼版", "生活用品", 89, "台灯,护眼")):
        dlg = PublishDialog(client, win.meta, win)
        dlg.title_input.setText(title)
        dlg.category_box.setCurrentText(cat)
        dlg.condition_box.setCurrentText("九成新")
        dlg.price_box.setValue(price)
        dlg.tags_input.setText(tags)
        QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (str(path), "图片"))
        dlg.choose_image()
        dlg.desc_input.setPlainText("成色很新，功能完好，配件齐全，校内当面交易，可小刀。")
        dlg.do_publish()
        wait_until(lambda: dlg.product_id is not None)
        created.append(dlg.product_id)
        if len(created) == 1:
            dlg.show()
            wait(200)
            dlg.grab().save(str(OUT / "15_publish_image.png"))
        dlg.close()

    win.home.reload()
    wait_until(lambda: any(p["id"] == created[0] for p in win.home.result.grid._products))
    wait(500)
    win.grab().save(str(OUT / "16_home_images.png"))

    bob = Client("127.0.0.1", PORT, timeout=10)
    bob.connect()
    bob.token = bob.call("auth.login", username="100002", password="123456")["token"]
    bob.call("message.send", product_id=created[0], content="耳机还在吗？可以小刀吗？")
    bob.call("message.send", product_id=created[1], content="台灯成色怎么样？")
    bob.close()
    win._refresh_unread()
    wait_until(lambda: "●" in win.nav_buttons[3].text())
    wait(300)
    win.grab().save(str(OUT / "17_unread_badge.png"))
    win.switch_page(3)
    wait_until(lambda: win.messages.scroll.isVisible())
    wait(400)
    win.grab().save(str(OUT / "18_messages.png"))

    win.switch_page(4)
    wait(900)
    win.profile.load_sentiment()
    wait(600)
    win.grab().save(str(OUT / "19_sentiment.png"))

    detail = DetailDialog(client, created[0], win)
    detail.show()
    wait_until(lambda: detail.title_label.text() == "索尼 WH-1000XM4 头戴降噪耳机")
    wait(300)
    detail.change_status()
    wait_until(lambda: (detail.product or {}).get("status") == "reserved")
    wait(500)
    detail.grab().save(str(OUT / "20_detail_status_image.png"))
    detail.close()

    win.close()
    client.close()
    server.shutdown()
    print("saved v1.1 shots to", OUT)


if __name__ == "__main__":
    main()
