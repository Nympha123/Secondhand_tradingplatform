"""新增功能的界面级测试（离屏）：筛选、图片、AI 估价、状态流转、消息中心、信誉。

用法： python tools/ui_features_test.py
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

from PyQt6.QtCore import QPoint, Qt  # noqa: E402
from PyQt6.QtGui import QFont  # noqa: E402
from PyQt6.QtWidgets import QApplication, QFileDialog, QLabel, QPushButton  # noqa: E402

from client.net import Client  # noqa: E402
from client.ui import theme  # noqa: E402
from client.ui.dialogs import BuyDialog, DetailDialog, DetailPage  # noqa: E402
from client.ui.main_window import MainWindow, PAGE_DETAIL, PAGE_PUBLISH, PAGE_TRADES  # noqa: E402
from client.ui.pages import TradesPage  # noqa: E402
from server.ai import AIClient  # noqa: E402
from server.db import Database  # noqa: E402
from server.net import TradeServer  # noqa: E402
from server.seed import seed_if_empty  # noqa: E402
from server.service import Service  # noqa: E402
from server.settings import SettingsStore  # noqa: E402

PORT = 18902
PASSED, FAILED = [], []


def check(name, ok, detail=""):
    (PASSED if ok else FAILED).append(name)
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  {detail}" if not ok else ""))


def main():
    tmp = ROOT / ".test-tmp"
    tmp.mkdir(exist_ok=True)
    db_path = tmp / "ui-features.db"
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
    data = client.call("auth.login", username="100001", password="123456")
    client.token = data["token"]
    client.user = data["user"]
    win = MainWindow(client)
    win.show()
    check("首页加载全部在售 12 件（含本人发布）",
          wait_until(lambda: len(win.home.result.grid._products) == 12))
    check("导航新增我的消息", win.nav_buttons[3].text().strip() == "我的消息")
    check("侧边栏 9 个导航含小易/交易历史/管理员AI管理", len(win.nav_buttons) == 9
          and win.nav_buttons[6].text().strip() == "小易"
          and win.nav_buttons[7].text().strip() == "交易历史"
          and win.nav_buttons[8].text().strip() == "AI 管理"
          and win.is_admin is True)
    check("交易历史是独立页面", hasattr(win, "trades") and win.trades is win.pages[7])
    check("个人中心不再占侧栏，嵌入设置账号与隐私",
          win.nav_buttons[4] is None and win.settings.profile is win.profile
          and win.pages[6] is win.assistant and win.pages[9] is win.detail)
    check("小易是独立页面且无悬浮窗",
          hasattr(win, "assistant") and win.assistant is win.pages[6]
          and not hasattr(win, "assistant_fab")
          and not win.nav_buttons[6].icon().isNull()
          and win.nav_buttons[6].icon().cacheKey() != win.nav_buttons[0].icon().cacheKey())
    check("搜索栏内合并放大镜与 AI 图标（AI 在右）",
          win.search.objectName() == "TopSearch"
          and win.search.search_button.iconSize().width() == 24
          and win.search.ai_button.iconSize().width() == 24
          and win.search.search_button.x() < win.search.ai_button.x()
          and not any(b.text() == "AI 语义搜索" for b in win.findChildren(QPushButton)))
    check("首页右侧刷新图标位于排序筛选图标左侧",
          win.home.refresh_btn.isVisible()
          and win.home.refresh_btn.x() < win.home.sort_filter_btn.x()
          and win.home.refresh_btn.y() == win.home.sort_filter_btn.y()
          and win.home.refresh_btn.width() == win.home.sort_filter_btn.width())

    print("\n[1] 首页排序与筛选弹层")
    fd = win.home.filter_dialog
    fd.sync_from_home()
    check("弹层标题行只有推荐好物",
          [l.text() for l in fd.findChildren(QLabel)] == ["推荐好物"],
          [l.text() for l in fd.findChildren(QLabel)])
    check("弹层改为无边框下拉且宽度收窄到三列",
          bool(fd.windowFlags() & Qt.WindowType.Popup)
          and bool(fd.windowFlags() & Qt.WindowType.FramelessWindowHint)
          and fd.width() <= 320, fd.width())
    check("筛选弹层无清空条件且按钮为应用",
          not hasattr(fd, "clear_btn") and not hasattr(win.home, "clear_filter_btn")
          and fd.apply_btn.text() == "应用", fd.apply_btn.text())
    check("弹层去掉成色/价格输入及三个标题行",
          all(not hasattr(fd, a) for a in ("cond_filter", "min_price_input", "max_price_input"))
          and all(not hasattr(win.home, a) for a in ("cond_filter", "min_price_input", "max_price_input"))
          and not any(t in ("排序与筛选", "排序", "分类")
                      for t in [l.text() for l in fd.findChildren(QLabel)]),
          [l.text() for l in fd.findChildren(QLabel)])
    fd.show()
    app.processEvents()
    chips = fd.chip_group.buttons()
    check("分类每行三个选项（3/3/2）",
          chips[0].y() == chips[1].y() == chips[2].y()
          and chips[3].y() == chips[4].y() == chips[5].y() > chips[2].y()
          and chips[6].y() == chips[7].y() > chips[5].y())
    check("排序下拉放在分类下方、成色价格原位置",
          fd.sort_box.geometry().top() > fd.chip_group.buttons()[0].geometry().bottom())
    fd.chip_group.buttons()[1].click()
    fd.sort_box.setCurrentIndex(fd.sort_box.findData("price_desc"))
    fd.reject()
    app.processEvents()
    check("关闭筛选不点应用不改当前条件",
          win.home.category == "全部" and win.home.sort == "new")
    check("首页排序与筛选合并为三横线图标入口",
          win.home.sort_filter_btn.isVisible()
          and not hasattr(win.home, "filter_btn")
          and win.home.sort_box.window() is fd
          and not win.home.sort_filter_btn.icon().isNull())
    fd.sync_from_home()
    fd.sort_box.setCurrentIndex(fd.sort_box.findData("price_asc"))
    fd.apply_btn.click()
    check("在排序筛选弹层点应用会同时改排序", wait_until(
        lambda: win.home.sort == "price_asc"
        and len(win.home.result.grid._products) > 1
        and all(win.home.result.grid._products[i]["price"]
                <= win.home.result.grid._products[i + 1]["price"]
                for i in range(len(win.home.result.grid._products) - 1))))
    fd.sync_from_home()
    fd.chip_group.buttons()[1].click()
    fd.apply_btn.click()
    check("在排序筛选弹层点应用可分类筛选", wait_until(
        lambda: win.home.category == "教材书籍"
        and win.home.result.grid._products
        and all(p["category"] == "教材书籍" for p in win.home.result.grid._products)))
    fd.sync_from_home()
    fd.chip_group.buttons()[0].click()
    fd.sort_box.setCurrentIndex(fd.sort_box.findData("new"))
    fd.apply_btn.click()
    check("切回全部分类并恢复全部 12 件", wait_until(
        lambda: win.home.category == "全部" and win.home.sort == "new"
        and len(win.home.result.grid._products) == 12))

    print("\n[1a] 语义搜索提示框")
    win.home.apply_search("台灯", semantic=True)
    check("语义搜索说明单独占整行提示框", wait_until(
        lambda: win.home.semantic_box.isVisible()
        and "理解为" in win.home.semantic_label.text()
        and win.home.semantic_box.width() > win.home.width() * 0.8),
          (win.home.semantic_box.width(), win.home.width(), win.home.semantic_label.text()))
    win.home.reset()
    check("重置后隐藏语义提示框并恢复商品", wait_until(
        lambda: not win.home.semantic_box.isVisible()
        and len(win.home.result.grid._products) == 12))

    print("\n[1b] 小易独立页面")
    win.switch_page(6)
    app.processEvents()
    check("左侧小易入口进入独立页面", win.stack.currentWidget() is win.assistant)
    before_ask = win.assistant.chat_layout.count()
    win.assistant.ask("可以退货吗")
    check("小易页面能收到回答", wait_until(
        lambda: win.assistant.chat_layout.count() >= before_ask + 2))
    check("小易页面保留多轮上下文历史",
          len(win.assistant._history) >= 2
          and win.assistant._history[-2].get("role") == "user"
          and win.assistant._history[-1].get("role") == "assistant")
    check("小易页面推荐追问随对话变化", any(
        "退" in b.text() or "凭证" in b.text() for b in win.assistant._suggestion_buttons))
    win.switch_page(0)

    print("\n[2] 发布 + 图片 + 估价")
    win.open_publish()
    check("发布入口进入独立页面而非弹窗",
          win.stack.currentIndex() == PAGE_PUBLISH and win.stack.currentWidget() is win.publish
          and win.publish.back_btn.isVisible())
    dialog = win.publish
    app.processEvents()
    check("独立页面返回键为无文字图标",
          dialog.back_btn.text() == "" and not dialog.back_btn.icon().isNull()
          and dialog.back_btn.toolTip() == "返回")
    ys = [w.mapTo(dialog, QPoint(0, 0)).y()
          for w in (dialog.title_input, dialog.category_box, dialog.price_box,
                    dialog.tags_input, dialog.desc_input, dialog.img_preview)]
    check("发布页为登录式纵向布局（名称/分类/价格/标签/介绍/图片）",
          ys == sorted(ys) and len(set(ys)) == len(ys), ys)
    dialog.title_input.setText("带图测试台灯")
    dialog.category_box.setCurrentText("生活用品")
    dialog.price_box.setValue(50)
    QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (str(ROOT / "shots" / "02_home.png"), "图片"))
    dialog.choose_image()
    check("选图后生成 base64", bool(dialog.image_b64) and bool(dialog.thumb_b64))
    check("预览图已显示", dialog.img_preview.pixmap() is not None and not dialog.img_preview.pixmap().isNull())
    dialog.tags_input.clear()
    dialog.desc_input.clear()
    dialog.fill_with_ai()
    check("点击AI填写自动补全价格/标签/介绍", wait_until(
        lambda: dialog.price_box.value() > 0 and bool(dialog.tags_input.text().strip())
        and len(dialog.desc_input.toPlainText()) > 10), dialog.ai_fill_hint.text())
    check("AI填写按钮在右下角", dialog.ai_fill_btn.isVisible()
          and dialog.ai_fill_btn.x() < dialog.submit.x())
    check("AI填写来源标记", "本地参考" in dialog.ai_fill_hint.text(), dialog.ai_fill_hint.text())
    dialog.estimate_price()
    check("AI 估价返回区间", wait_until(lambda: dialog._estimate is not None, 15),
          dialog.estimate_label.text())
    est = dialog._estimate or {}
    check("估价区间合法", est.get("low", 0) > 0 and est.get("high", 0) >= est.get("low", 0))
    dialog.apply_estimated_price()
    check("采用建议价写入价格框", dialog.price_box.value() > 0)
    dialog.do_publish()
    check("带图商品发布成功", wait_until(lambda: dialog.product_id is not None))
    pid = dialog.product_id
    check("发布成功后返回之前的页面", wait_until(lambda: win.stack.currentIndex() == 0))

    print("\n[3] 卡片与详情显示图片/状态")
    win.home.reload()
    wait(600)
    check("首页显示本人新发布的商品", any(p["id"] == pid for p in win.home.result.grid._products))
    mine_row = next((p for p in client.call("product.mine")["items"] if p["id"] == pid), None)
    check("我的发布仍能看到，且返回缩略图", bool(mine_row and mine_row.get("has_image")
                                             and mine_row.get("thumb")))
    img_label = None
    for lp in win.home.result.grid.findChildren(QLabel):
        if lp.pixmap() is not None and not lp.pixmap().isNull() and lp.width() >= 200:
            img_label = lp
            break
    check("卡片渲染缩略图", img_label is not None)

    print("\n[3b] 商品详情独立页面")
    win.open_detail(pid)
    detail = win.detail
    check("点商品进入详情独立页面（不是弹窗）",
          win.stack.currentIndex() == PAGE_DETAIL
          and wait_until(lambda: detail.title_label.text() == "带图测试台灯"))
    check("详情页大图为 360×360", detail.mark.width() == 360 and detail.mark.height() == 360)
    check("详情封面为图片", detail.mark.pixmap() is not None and not detail.mark.pixmap().isNull())
    check("详情页返回键为无文字图标", detail.back_btn.isVisible()
          and detail.back_btn.text() == "" and not detail.back_btn.icon().isNull())
    check("商品详情有AI评估按钮且在收藏前",
          detail.ai_assess_btn.isVisible() and detail.ai_assess_btn.text() == "AI评估"
          and detail.ai_assess_btn.x() < detail.fav_btn.x())
    detail.assess_product()
    check("AI评估可生成图文总结", wait_until(
        lambda: detail.ai_assess_label.text() and "失败" not in detail.ai_assess_label.text()
        and "正在" not in detail.ai_assess_label.text()
        and len(detail.ai_assess_label.text()) > 10), detail.ai_assess_label.text())
    check("AI评估结果显示在详情页", detail.ai_assess_panel.isVisible())
    check("卖家看到状态按钮", detail.status_btn.isVisible() and detail.status_btn.text() == "标记已预订")
    detail.change_status()
    check("状态流转为已预订", wait_until(lambda: (detail.product or {}).get("status") == "reserved", 8))
    check("状态按钮变为标记已售出", wait_until(lambda: detail.status_btn.text() == "标记已售出"))
    detail.change_status()
    check("状态流转为已售出", wait_until(lambda: (detail.product or {}).get("status") == "sold", 8))
    detail.back_btn.click()
    check("详情返回按钮回到之前的首页", wait_until(lambda: win.stack.currentIndex() == 0))

    print("\n[4] 未读消息与消息中心")
    bob = Client("127.0.0.1", PORT, timeout=10)
    bob.connect()
    bob_login = bob.call("auth.login", username="100002", password="123456")
    bob.token = bob_login["token"]
    bob_id = bob_login["user"]["id"]
    bob.call("message.send", product_id=pid, content="老板，这台灯还在吗？可以小刀吗？")
    check("未读计数变为 1", wait_until(lambda: client.call("message.unread")["count"] == 1, 5))
    win._refresh_unread()
    check("导航显示未读角标", wait_until(lambda: "● 1" in win.nav_buttons[3].text()))
    win.switch_page(3)
    check("消息中心列出会话", wait_until(lambda: win.messages.scroll.isVisible()))
    check("未读状态显示", wait_until(lambda: any(
        "未读" in l.text() for l in win.messages.list_widget.findChildren(QLabel))))
    client.call("message.list", product_id=pid)
    win._refresh_unread()
    check("打开会话后角标清零", wait_until(lambda: "●" not in win.nav_buttons[3].text()))

    print("\n[4b] 交易历史与五星评分")
    trade_created = client.call("trade.create", product_id=pid, buyer_id=bob_id)
    tid = int(trade_created.get("transaction_id") or 0)
    check("登记成交成功", tid > 0 and trade_created.get("status") == "sold")
    win.switch_page(PAGE_TRADES)
    check("交易历史页显示卖出记录", wait_until(lambda: len(win.trades._all_items) == 1
          and win.trades._all_items[0]["id"] == tid
          and win.trades._all_items[0]["my_role"] == "seller"))
    check("交易历史有买/卖两个标签",
          win.trades.buy_tab.text() == "我买到的" and win.trades.sell_tab.text() == "我卖出的")
    win.trades.sell_tab.click()
    check("切换到卖出标签显示记录", wait_until(lambda: len(win.trades.rating_widgets) == 1))
    check("卖出记录有五星评分控件",
          tid in win.trades.rating_widgets and len(win.trades.rating_widgets[tid].buttons) == 5)
    win.trades.rating_widgets[tid].buttons[4].click()
    check("点击五星后评分保存到交易记录", wait_until(
        lambda: next((t for t in win.trades._all_items if t["id"] == tid), {}).get("my_rating") == 5))
    buyer_view = TradesPage(bob)
    buyer_view.reload()
    check("买家也能看到这笔买入历史", wait_until(
        lambda: len(buyer_view._all_items) == 1
        and buyer_view._all_items[0]["my_role"] == "buyer"
        and buyer_view._all_items[0]["id"] == tid))
    buyer_view.deleteLater()

    print("\n[4c] 虚拟购买支付")
    buy_pid = client.call("product.publish", title="立即购买测试耳机", description="模拟支付购买测试",
                          price=32, category="数码电子", condition="九成新")["product_id"]
    buy_view = DetailPage(bob, buy_pid)
    buy_view.show()
    check("买家详情页显示立即购买按钮", wait_until(
        lambda: buy_view.product is not None and buy_view.buy_btn.isVisible()))
    buy_dialog = BuyDialog(bob, buy_view.product, buy_view)
    buy_dialog._pay()
    check("虚拟支付生成交易记录", wait_until(lambda: buy_dialog.transaction_id > 0))
    buy_dialog.close()
    buy_view.reload()
    check("购买后详情变为已售出并隐藏购买按钮", wait_until(
        lambda: (buy_view.product or {}).get("status") == "sold" and not buy_view.buy_btn.isVisible()))
    check("虚拟购买进入买家的交易历史", any(
        t.get("id") == buy_dialog.transaction_id and t.get("my_role") == "buyer"
        and t.get("title") == "立即购买测试耳机"
        for t in bob.call("trade.list")["items"]))
    check("虚拟购买扣减买家硬币并打给卖家",
          bob.call("auth.me")["stats"]["coins"] == 968
          and client.call("auth.me")["stats"]["coins"] == 1032,
          (bob.call("auth.me")["stats"]["coins"], client.call("auth.me")["stats"]["coins"]))
    buy_view.close()
    bob.close()

    print("\n[5] 个人中心四项统计与信誉")
    win.switch_page(4)

    def stat_map():
        out = {}
        for i in range(win.profile.stats_layout.count()):
            holder = win.profile.stats_layout.itemAt(i).widget()
            if not holder:
                continue
            labels = holder.findChildren(QLabel)
            if len(labels) >= 2:
                out[labels[1].text()] = labels[0].text()
        return out

    check("个人中心显示发布/收藏/收到留言/信誉/硬币五项",
          wait_until(lambda: set(stat_map()) >= {"发布", "收藏", "收到留言", "信誉", "硬币"}),
          stat_map())
    check("个人中心硬币余额同步为 1032", wait_until(
        lambda: stat_map().get("硬币") == "1032"), stat_map())
    check("信誉是自动计算的 0~100 数值",
          wait_until(lambda: stat_map().get("信誉", "").isdigit()
                     and 0 <= int(stat_map()["信誉"]) <= 100), stat_map())
    check("留言情感分布面板已移除",
          not hasattr(win.profile, "senti_bars")
          and not any("留言情感分布" in l.text() for l in win.profile.findChildren(QLabel)))
    old_get_avatar = QFileDialog.getOpenFileName
    QFileDialog.getOpenFileName = staticmethod(
        lambda *a, **k: (str(ROOT / "seed_images" / "01.jpg"), "图片"))
    try:
        win.profile.choose_avatar()
    finally:
        QFileDialog.getOpenFileName = old_get_avatar
    check("点击个人中心头像上传并显示图片",
          wait_until(lambda: win.profile.avatar.pixmap() is not None
                     and not win.profile.avatar.pixmap().isNull()))
    check("头像已保存到账号", bool(client.call("auth.me")["user"].get("avatar")))

    print("\n[6] 我的发布状态筛选")
    win.switch_page(2)
    wait(500)
    win.my_products.status_filter.setCurrentIndex(win.my_products.status_filter.findData("sold"))
    wait(200)
    items = win.my_products._all_items
    check("我的发布含已售出商品", any(p["status"] == "sold" for p in items))

    win.close()
    client.close()
    server.shutdown()
    print(f"\n结果：{len(PASSED)} 通过 / {len(FAILED)} 失败")
    if FAILED:
        print("失败项：" + "，".join(FAILED))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
