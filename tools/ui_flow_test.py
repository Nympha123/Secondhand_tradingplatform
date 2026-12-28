"""界面级联调测试（离屏）：登录 → 首页 → 收藏 → 发布 → 详情 → AI 客服。

用法： python tools/ui_flow_test.py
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

from PyQt6.QtGui import QFont  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from client.net import Client  # noqa: E402
from client.ui import theme  # noqa: E402
from client.ui.dialogs import AssistantDialog, DetailDialog  # noqa: E402
from client.ui.login import LoginWindow  # noqa: E402
from client.ui.pages import AISettingsPage  # noqa: E402
from client.ui.main_window import MainWindow, PAGE_AI_ADMIN, PAGE_PUBLISH  # noqa: E402
from config import load_config  # noqa: E402
from server.ai import AIClient  # noqa: E402
from server.db import Database  # noqa: E402
from server.net import TradeServer  # noqa: E402
from server.seed import seed_if_empty  # noqa: E402
from server.service import Service  # noqa: E402
from server.settings import SettingsStore  # noqa: E402

PORT = 18899
PASSED, FAILED = [], []


def check(name, ok, detail=""):
    (PASSED if ok else FAILED).append(name)
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  {detail}" if not ok else ""))


def wait_until(app, cond, timeout=8.0):
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    app.processEvents()
    return cond()


def main():
    tmp = ROOT / ".test-tmp"
    tmp.mkdir(exist_ok=True)
    db_path = tmp / "ui-test.db"
    if db_path.exists():
        db_path.unlink()
    db = Database(db_path)
    ai = AIClient({**load_config(), "ai": {"enabled": False, "api_key": ""}})
    seed_if_empty(db, ai)
    store = SettingsStore(db, {"enabled": False, "api_key": ""})
    server = TradeServer("127.0.0.1", PORT, Service(db, ai, store), verbose=False)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    time.sleep(0.4)

    app = QApplication(sys.argv)
    app.setFont(QFont("Microsoft YaHei UI", 10))
    app.setStyleSheet(theme.QSS)

    holder = {}

    def on_login(client):
        holder["client"] = client

    print("\n[1] 登录窗口")
    login = LoginWindow()
    login._server = lambda: ("127.0.0.1", PORT)
    login.login_user.setText("100002")
    login.login_pass.setText("123456")
    login.logged_in.connect(on_login)
    login.show()
    login.do_login()
    check("异步登录成功", wait_until(app, lambda: "client" in holder), login.error.text())
    check("登录后拿到用户", holder.get("client") and holder["client"].user["username"] == "100002")
    login.close()

    client = holder["client"]
    print("\n[2] 主窗口与商品列表")
    win = MainWindow(client)
    win.show()
    check("商品网格已加载全部12件（含本人4件）", wait_until(
        app, lambda: len(win.home.result.grid._products) == 12),
          len(win.home.result.grid._products))
    check("首页包含本人发布", wait_until(app, lambda: any(
        p["seller_id"] == client.user["id"] for p in win.home.result.grid._products)))
    check("分类按钮 8 个", len(win.home.chip_group.buttons()) == 8)

    print("\n[3] 分类筛选与搜索")
    win.home._on_category("教材书籍")
    check("分类筛选生效", wait_until(
        app, lambda: win.home.result.grid._products and
        all(p["category"] == "教材书籍" for p in win.home.result.grid._products)))
    win.search.setText("耳机")
    win.do_search()
    check("搜索命中 AirPods", wait_until(
        app, lambda: any("AirPods" in p["title"] for p in win.home.result.grid._products)))

    print("\n[4] 收藏")
    pid = win.home.result.grid._products[0]["id"]
    fav_before = len(client.call("favorite.list")["items"])
    win.toggle_favorite(pid, True)
    check("收藏写入成功", wait_until(
        app, lambda: len(client.call("favorite.list")["items"]) == fav_before + 1))
    win.switch_page(1)
    check("收藏页展示该商品", wait_until(
        app, lambda: any(p["id"] == pid for p in win.favorites.result.grid._products)))

    print("\n[5] 发布（含 AI 生成描述）")
    win.switch_page(0)
    win.open_publish()
    check("发布入口为独立页面", win.stack.currentIndex() == PAGE_PUBLISH
          and win.stack.currentWidget() is win.publish)
    page = win.publish
    page.title_input.setText("界面测试商品 折叠台灯")
    page.category_box.setCurrentText("生活用品")
    page.price_box.setValue(42)
    page.generate_description()
    check("AI 生成描述返回内容", wait_until(app, lambda: len(page.desc_input.toPlainText()) > 20))
    check("来源标记为本地模板", "本地" in page.ai_hint.text(), page.ai_hint.text())
    page.do_publish()
    check("发布成功并回到首页", wait_until(
        app, lambda: page.product_id is not None and win.stack.currentIndex() == 0))

    print("\n[6] 详情与留言")
    new_id = page.product_id
    detail = DetailDialog(client, new_id, win)
    detail.show()
    check("详情标题正确", wait_until(
        app, lambda: "折叠台灯" in detail.title_label.text()), detail.title_label.text())
    check("卖家看到下架按钮", detail.delete_btn.isVisible())
    check("卖家在无留言时不能回复", wait_until(app, lambda: not detail.msg_input.isEnabled()))

    buyer = Client("127.0.0.1", PORT, timeout=5)
    buyer.connect()
    buyer.token = buyer.call("auth.login", username="100001", password="123456")["token"]
    buyer_detail = DetailDialog(buyer, new_id, win)
    buyer_detail.show()
    check("买家可以打开详情", wait_until(app, lambda: buyer_detail.title_label.text() != "加载中…"))
    buyer_detail.msg_input.setText("这个灯还亮吗？")
    buyer_detail.send_message()
    check("留言发送成功", wait_until(app, lambda: buyer_detail.msg_count.text() == "1 条"),
          buyer_detail.msg_count.text())
    check("情感标注已回填", "情感" in buyer_detail.sentiment_hint.text())
    buyer_detail.close()
    detail.load_messages()
    check("卖家刷新后能看到留言", wait_until(app, lambda: detail.msg_input.isEnabled()))
    detail.close()
    buyer.close()

    print("\n[7] AI 客服")
    assistant = AssistantDialog(client, {"id": new_id})
    assistant.show()
    before = assistant.chat_layout.count()
    assistant.ask("可以退货吗")
    check("客服给出回答", wait_until(app, lambda: assistant.chat_layout.count() >= before + 2))
    check("推荐追问随当前对话自动切换", wait_until(
        app, lambda: any("退" in b.text() or "凭证" in b.text() or "瑕疵" in b.text()
                         for b in assistant._suggestion_buttons)),
        [b.text() for b in assistant._suggestion_buttons])
    first_suggestions = [b.text() for b in assistant._suggestion_buttons]
    assistant.ask("可以当面交易吗")
    check("第二类问题后推荐继续变化", wait_until(
        app, lambda: [b.text() for b in assistant._suggestion_buttons] != first_suggestions
        and any("见面" in b.text() or "时间" in b.text() or "当面" in b.text()
                or "验货" in b.text() for b in assistant._suggestion_buttons)),
        [b.text() for b in assistant._suggestion_buttons])
    assistant.close()

    print("\n[8] 设置页 / 账号与隐私 / 管理员AI管理")
    win.switch_page(5)
    app.processEvents()
    check("设置页默认是客户端设置，不再直接显示AI接口",
          win.stack.currentIndex() == 5 and hasattr(win.settings, "window_btn")
          and not hasattr(win.settings, "base_edit"))
    check("普通用户侧栏不显示AI管理",
          win.is_admin is False and win.ai_nav_btn is None
          and win.nav_buttons[PAGE_AI_ADMIN] is None)
    before_admin = win.stack.currentIndex()
    win.switch_page(PAGE_AI_ADMIN)
    check("普通用户不能进入AI管理页", win.stack.currentIndex() == before_admin)
    check("设置页提供存储地址/窗口全屏/日夜间选项",
          bool(win.settings.storage_label.text().strip())
          and hasattr(win.settings, "fullscreen_btn")
          and hasattr(win.settings, "window_btn")
          and hasattr(win.settings, "night_btn")
          and hasattr(win.settings, "day_btn"))
    win.settings.fullscreen_btn.click()
    app.processEvents()
    check("点击全屏切换到全屏", win.isFullScreen())
    win.settings.window_btn.click()
    app.processEvents()
    check("点击窗口切回窗口", not win.isFullScreen())
    win.settings.night_btn.click()
    app.processEvents()
    check("夜间主题保存并应用",
          (load_config().get("client") or {}).get("theme") == "night"
          and app.styleSheet() == theme.style_sheet("night"))
    win.settings.day_btn.click()
    app.processEvents()
    check("切回日间主题", (load_config().get("client") or {}).get("theme") == "day")
    win.settings.account_btn.click()
    app.processEvents()
    check("账号与隐私已嵌入设置页", win.profile.isVisible()
          and win.settings.pages.currentIndex() == 1)

    admin_client = Client("127.0.0.1", PORT, timeout=5)
    admin_client.connect()
    admin_client.token = admin_client.call("auth.login", username="100001", password="123456")["token"]
    admin_client.user = admin_client.call("auth.me")["user"]
    admin_win = MainWindow(admin_client)
    admin_win.show()
    check("100001 是管理员且侧栏显示AI管理",
          admin_client.user.get("is_admin") is True and admin_win.is_admin
          and admin_win.ai_nav_btn is not None
          and admin_win.nav_buttons[PAGE_AI_ADMIN].text().strip() == "AI 管理")
    admin_win.switch_page(PAGE_AI_ADMIN)
    admin_page = admin_win.ai_manage
    admin_page.reload()
    check("管理员身份被识别", wait_until(app, lambda: "管理员" in admin_page.role_label.text()),
          admin_page.role_label.text())
    admin_page.chk_enabled.setChecked(True)
    admin_page.base_edit.setText("https://api.deepseek.com/v1")
    admin_page.model_edit.setText("deepseek-chat")
    admin_page.timeout_box.setValue(30)
    admin_page.save()
    check("管理员保存成功", wait_until(app, lambda: "保存成功" in admin_page.message.text()),
          admin_page.message.text())
    check("保存后仍是本地兜底（没填 Key）", admin_page.state_chip.text() == "本地兜底",
          admin_page.state_chip.text())
    admin_page.deleteLater()
    admin_win.close()
    admin_client.close()

    win.close()
    client.close()
    server.shutdown()

    # 测试会把登录地址写进 config.json，这里恢复默认端口，避免影响正式运行
    from config import save_config
    cfg = load_config()
    cfg["server"].update({"host": "127.0.0.1", "port": 8888})
    cfg["client"] = {"host": "", "port": 8888}
    save_config(cfg)

    print(f"\n结果：{len(PASSED)} 通过 / {len(FAILED)} 失败")
    if FAILED:
        print("失败项：" + "，".join(FAILED))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
