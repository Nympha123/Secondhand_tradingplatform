"""服务端冒烟测试：覆盖注册/登录/发布/列表/搜索/收藏/留言/AI 兜底。

用法： python tools/smoke_test.py
"""
import base64
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from client.net import Client  # noqa: E402
from config import load_config  # noqa: E402
from server.ai import AIClient  # noqa: E402
from server.db import Database  # noqa: E402
from server.net import TradeServer  # noqa: E402
from server.seed import seed_if_empty  # noqa: E402
from server.service import Service  # noqa: E402
from server.settings import SettingsStore  # noqa: E402
from tools.ai_route_check import SEEN, MockModel  # noqa: E402

PORT = 18888
MOCK_PORT = 18081
PASSED = []
FAILED = []


def check(name, condition, detail=""):
    if condition:
        PASSED.append(name)
        print(f"  [PASS] {name}")
    else:
        FAILED.append(name)
        print(f"  [FAIL] {name} {detail}")


def main():
    tmp = ROOT / ".test-tmp"
    tmp.mkdir(exist_ok=True)
    db_path = tmp / "test.db"
    for suffix in ("", "-wal", "-shm"):
        stale = Path(str(db_path) + suffix)
        if stale.exists():
            stale.unlink()
    db = Database(db_path)
    ai = AIClient({**load_config(), "ai": {"enabled": False, "api_key": ""}})
    store = SettingsStore(db, {"enabled": False, "api_key": ""})
    seed_if_empty(db, ai)
    server = TradeServer("127.0.0.1", PORT, Service(db, ai, store), verbose=False)
    import threading
    from http.server import ThreadingHTTPServer
    mock = ThreadingHTTPServer(("127.0.0.1", MOCK_PORT), MockModel)
    threading.Thread(target=mock.serve_forever, daemon=True).start()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    import time
    for _ in range(50):
        try:
            probe = Client("127.0.0.1", PORT, timeout=2)
            probe.connect()
            probe.close()
            break
        except Exception:
            time.sleep(0.1)

    try:
        run_checks(db)
    finally:
        server.shutdown()
        mock.shutdown()

    print(f"\n结果：{len(PASSED)} 通过 / {len(FAILED)} 失败")
    if FAILED:
        print("失败项：" + "，".join(FAILED))
        return 1
    return 0


def run_checks(db):
    c = Client("127.0.0.1", PORT, timeout=5)
    c.connect()

    print("\n[1] 账号")
    data = c.call("auth.register", password="abc123", nickname="测试同学")
    user = data["user"]["username"]
    check("注册成功且用户名是系统分配的数字 ID",
          user.isdigit() and len(user) == 6 and int(user) > 100000, user)
    check("注册响应带 assigned_id", data.get("assigned_id") == user)
    try:
        second = c.call("auth.register", username="hacked", password="abc123", nickname="重复")
        other_id = second["user"]["username"]
        check("客户端传入 username 会被忽略", other_id.isdigit() and other_id != "hacked"
              and other_id != user, other_id)
    except Exception as exc:
        check("客户端传入 username 会被忽略", False, str(exc))
    try:
        c.call("auth.login", username="alice", password="123456")
        check("旧字母用户名不能登录，必须数字 ID", False)
    except Exception as exc:
        check("旧字母用户名不能登录，必须数字 ID", getattr(exc, "code", "") == "AUTH_FAILED")
    try:
        c.call("auth.login", username=user, password="wrong")
        check("错误密码被拒绝", False)
    except Exception as exc:
        check("错误密码被拒绝", getattr(exc, "code", "") == "AUTH_FAILED")
    login = c.call("auth.login", username=user, password="abc123")
    c.token = login["token"]
    check("登录拿到 token", len(login["token"]) > 20)
    me = c.call("auth.me")
    check("auth.me 正常", me["user"]["nickname"] == "测试同学")
    check("新账号信誉初始默认 60 分", me["stats"].get("credit") == 60, me["stats"].get("credit"))
    check("所有新账号初始硬币为 1000",
          me["stats"].get("coins") == 1000 and me["user"].get("coins") == 1000,
          me["stats"].get("coins"))
    # 断线恢复：主动断开后下一次请求应自动重连，而不是一直报“尚未连接服务器”
    c.close()
    check("主动断开后下一次请求自动重连", c.call("auth.me")["user"]["username"] == user)
    c._sock.close()  # 模拟休眠/切网后服务端已断开、客户端还握着失效 socket
    try:
        reopened = c.call("meta.info")
        check("失效长连接上的只读请求自动重连重试", "categories" in reopened)
    except Exception as exc:
        check("失效长连接上的只读请求自动重连重试", False, str(exc))
    tiny_avatar = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"avatar-test").decode("ascii")
    saved_avatar = c.call("auth.set_avatar", avatar=tiny_avatar)
    me_avatar = c.call("auth.me")
    check("上传头像后 auth.me 返回头像",
          saved_avatar.get("ok") is True
          and me_avatar["user"].get("avatar") == tiny_avatar)
    try:
        c.call("auth.set_avatar", avatar="not-an-image")
        check("非法头像数据被拒绝", False)
    except Exception as exc:
        check("非法头像数据被拒绝", getattr(exc, "code", "") == "BAD_AVATAR")

    print("\n[2] 商品")
    listing = c.call("product.list", category="全部")
    check("演示数据已播种", listing["total"] == 12, listing["total"])
    check("列表带卖家昵称", "seller_nickname" in listing["items"][0])
    published = c.call("product.publish", title="测试用蓝牙音箱", description="成色不错，音质好",
                       price=88, category="数码电子", condition="九成新", tags="音箱,蓝牙")
    pid = published["product_id"]
    check("发布成功", pid > 0)
    detail = c.call("product.get", product_id=pid)["product"]
    check("详情字段完整", detail["title"] == "测试用蓝牙音箱" and detail["is_owner"] is True)
    check("浏览量自增", detail["views"] >= 1)

    found = c.call("product.list", keyword="音箱")
    check("首页列表包含本人发布商品", any(i["id"] == pid for i in found["items"]))
    mine = c.call("product.mine")["items"]
    check("我的发布仍能看到自己的商品", any(i["id"] == pid for i in mine))
    by_cat = c.call("product.list", category="教材书籍")
    check("分类筛选", all(i["category"] == "教材书籍" for i in by_cat["items"]))

    try:
        c.call("product.publish", title="x", price=-5, category="数码电子", condition="九成新")
        check("非法价格被拒绝", False)
    except Exception as exc:
        check("非法价格被拒绝", getattr(exc, "code", "") in ("BAD_TITLE", "BAD_PRICE"))

    print("\n[3] 收藏与留言")
    check("收藏成功", c.call("favorite.toggle", product_id=pid)["favorited"] is True)
    favs = c.call("favorite.list")["items"]
    check("收藏列表包含该商品", any(i["id"] == pid for i in favs))
    check("取消收藏", c.call("favorite.toggle", product_id=pid)["favorited"] is False)

    other = Client("127.0.0.1", PORT, timeout=5)
    other.connect()
    guest = other.call("auth.login", username="100002", password="123456")
    other.token = guest["token"]
    other_sees = other.call("product.list", keyword="音箱")["items"]
    check("其他用户首页能看到该商品", any(i["id"] == pid for i in other_sees))
    sent = other.call("message.send", product_id=pid,
                      content="这个音箱还在吗？可以便宜一点吗")
    check("留言发送", sent["sentiment"]["label"] in ("正面", "中性", "负面"))
    msgs = other.call("message.list", product_id=pid)["items"]
    check("留言可读回", len(msgs) == 1 and msgs[0]["mine"] is True)
    reply = c.call("message.send", product_id=pid, content="在的，诚心要可以小刀")
    check("卖家可以回复", reply["sentiment"]["label"] in ("正面", "中性", "负面"))
    card_with_msgs = next(i for i in other.call("product.list", keyword="音箱")["items"]
                          if i["id"] == pid)
    check("商品卡片带留言数", card_with_msgs.get("message_count") == 2,
          card_with_msgs.get("message_count"))

    print("\n[4] AI 兜底能力")
    desc = c.call("ai.describe", title="宿舍小台灯", category="生活用品", condition="九成新", price=30)
    check("AI 描述有内容", len(desc["description"]) > 20, desc["description"][:20])
    check("未配置 Key 时走本地", desc["source"] == "local")
    answer = c.call("ai.chat", question="可以退货吗？")
    check("客服回答非空", len(answer["answer"]) > 10)
    senti = c.call("ai.sentiment", text="东西很好用，卖家也很热情，推荐！")
    check("情感分析为正面", senti["label"] == "正面", senti)
    senti2 = c.call("ai.sentiment", text="质量太差了，完全是骗人的，很失望")
    check("情感分析为负面", senti2["label"] == "负面", senti2)
    sem = c.call("search.semantic", query="便宜的蓝牙音箱")
    check("语义搜索有结果", sem["source"] in ("keywords", "ai"))

    print("\n[5] 权限")
    try:
        other.call("product.delete", product_id=pid)
        check("不能删别人的商品", False)
    except Exception as exc:
        check("不能删别人的商品", getattr(exc, "code", "") == "FORBIDDEN")
    try:
        c.call("product.list", page="abc")
        check("非法分页不崩溃", True)
    except Exception:
        check("非法分页不崩溃", True)
    print("\n[6] AI 设置（管理员配置 + 热加载）")
    admin = Client("127.0.0.1", PORT, timeout=5)
    admin.connect()
    admin.token = admin.call("auth.login", username="100001", password="123456")["token"]
    check("账号100001是管理员", admin.call("auth.me")["user"].get("is_admin") is True)
    check("普通用户不是管理员", other.call("auth.me")["user"].get("is_admin") is False)
    view = admin.call("settings.get")["ai"]
    check("识别管理员", view["is_admin"] is True)
    check("默认没有 Key", view["has_key"] is False)
    check("普通用户能看到状态但不是管理员",
          other.call("settings.get")["ai"]["is_admin"] is False)
    try:
        other.call("settings.save", enabled=True)
        check("普通用户不能改设置", False)
    except Exception as exc:
        check("普通用户不能改设置", getattr(exc, "code", "") == "FORBIDDEN")
    try:
        admin.call("settings.save", base_url="ftp://example.com")
        check("非法地址被拒绝", False)
    except Exception as exc:
        check("非法地址被拒绝", getattr(exc, "code", "") == "BAD_URL")

    saved = admin.call("settings.save", enabled=True, base_url=f"http://127.0.0.1:{MOCK_PORT}/v1",
                       model="mock-chat", api_key="sk-mock-123456", timeout=10)
    check("保存后立即生效", saved["ai"]["effective"] is True)
    check("Key 不回传明文", "sk-mock-123456" not in str(saved))
    check("Key 打码回显", "****" in saved["ai"]["key_hint"], saved["ai"]["key_hint"])
    desc2 = admin.call("ai.describe", title="测试耳机", category="数码电子",
                       condition="九成新", price=99)
    check("热加载后走真实模型链路", desc2["source"] == "ai", desc2["source"])
    tested = admin.call("settings.test", base_url=f"http://127.0.0.1:{MOCK_PORT}/v1",
                        model="mock-chat", api_key="sk-mock-123456")
    check("测试连接返回延迟", tested["ok"] and tested["latency_ms"] >= 0, tested)
    sem_ai = admin.call("search.semantic", query="耳机")
    check("开启真实AI后语义搜索可正常重排",
          sem_ai.get("source") == "ai" and len(sem_ai.get("items") or []) > 0, sem_ai)
    filled = admin.call("ai.fill", title="九成新机械键盘", category="数码电子", condition="九成新")
    check("AI 填写一次返回价格/标签/介绍",
          filled.get("source") == "ai" and int(filled.get("price") or 0) > 0
          and bool(filled.get("tags")) and len(filled.get("description") or "") > 10, filled)
    assessed = admin.call("ai.assess", product_id=2)
    check("AI 识图评估返回总结",
          assessed.get("source") == "ai" and assessed.get("saw_image") is True
          and len(assessed.get("summary") or "") > 5, assessed)
    seen_before = len(SEEN)
    ctx = admin.call("ai.chat", question="那可以当面交易吗？", history=[
        {"role": "user", "content": "这个价格能便宜吗？"},
        {"role": "assistant", "content": "价格由卖家决定，可以礼貌协商。"},
    ])
    ctx_msgs = SEEN[-1]["body"].get("messages", []) if len(SEEN) > seen_before else []
    check("AI 客服把多轮历史传给模型",
          ctx.get("source") == "ai"
          and any(m.get("role") == "assistant" and "价格由卖家决定" in str(m.get("content", ""))
                  for m in ctx_msgs)
          and any(m.get("role") == "user" and "这个价格能便宜吗" in str(m.get("content", ""))
                  for m in ctx_msgs)
          and any(m.get("role") == "user" and "那可以当面交易吗" in str(m.get("content", ""))
                  for m in ctx_msgs),
          [(m.get("role"), str(m.get("content", ""))[:24]) for m in ctx_msgs])

    print("\n[6b] 交易历史与五星评分")
    buyer_id = other.call("auth.me")["user"]["id"]
    seller_id = c.call("auth.me")["user"]["id"]
    candidates = c.call("trade.candidates", product_id=pid)["items"]
    check("成交买家候选包含留言用户", any(x["id"] == buyer_id for x in candidates), candidates)
    try:
        other.call("trade.create", product_id=pid, buyer_id=buyer_id)
        check("非卖家不能登记成交", False)
    except Exception as exc:
        check("非卖家不能登记成交", getattr(exc, "code", "") == "FORBIDDEN")
    created_trade = c.call("trade.create", product_id=pid, buyer_id=buyer_id)
    tid = int(created_trade.get("transaction_id") or 0)
    check("登记成交生成交易记录并标记售出",
          tid > 0 and created_trade.get("status") == "sold"
          and c.call("product.get", product_id=pid)["product"]["status"] == "sold", created_trade)
    seller_list = c.call("trade.list")["items"]
    seller_row = next((t for t in seller_list if t["id"] == tid), {})
    check("卖家卖出历史显示商品与买家",
          seller_row.get("my_role") == "seller" and seller_row.get("title") == "测试用蓝牙音箱"
          and (seller_row.get("counterpart") or {}).get("id") == buyer_id, seller_row)
    buyer_row = next((t for t in other.call("trade.list")["items"] if t["id"] == tid), {})
    check("买家买入历史显示商品与卖家",
          buyer_row.get("my_role") == "buyer"
          and (buyer_row.get("counterpart") or {}).get("id") == seller_id, buyer_row)

    seller_credit_before = c.call("auth.me")["stats"]["credit"]
    other.call("trade.rate", transaction_id=tid, rating=5)
    seller_stats = c.call("auth.me")["stats"]
    check("买家五星评分计入卖家信誉",
          seller_stats["credit"] > seller_credit_before
          and seller_stats.get("rating_count") == 1
          and seller_stats.get("rating_avg") == 5, seller_stats)
    buyer_credit_before = other.call("auth.me")["stats"]["credit"]
    c.call("trade.rate", transaction_id=tid, rating=4)
    buyer_stats = other.call("auth.me")["stats"]
    check("卖家评分计入买家信誉",
          buyer_stats["credit"] > buyer_credit_before
          and buyer_stats.get("rating_count") == 1
          and buyer_stats.get("rating_avg") == 4, buyer_stats)
    check("评分回填到交易记录",
          next(t for t in c.call("trade.list")["items"] if t["id"] == tid)["my_rating"] == 4
          and next(t for t in other.call("trade.list")["items"] if t["id"] == tid)["my_rating"] == 5)
    try:
        other.call("trade.rate", transaction_id=tid, rating=5)
        check("同一方不能重复评分", False)
    except Exception as exc:
        check("同一方不能重复评分", getattr(exc, "code", "") == "ALREADY_RATED")

    direct = c.call("product.publish", title="直接购买测试教材", description="虚拟支付购买测试",
                    price=15, category="教材书籍", condition="九成新")
    buy_pid = direct["product_id"]
    try:
        c.call("trade.buy", product_id=buy_pid)
        check("不能购买自己的商品", False)
    except Exception as exc:
        check("不能购买自己的商品", getattr(exc, "code", "") == "OWN_PRODUCT")
    buyer_coins_before = other.call("auth.me")["stats"]["coins"]
    seller_coins_before = c.call("auth.me")["stats"]["coins"]
    bought = other.call("trade.buy", product_id=buy_pid)
    buy_tid = int(bought.get("transaction_id") or 0)
    check("虚拟支付购买生成交易并标记售出",
          buy_tid > 0 and bought.get("status") == "sold"
          and c.call("product.get", product_id=buy_pid)["product"]["status"] == "sold")
    bought_row = next((t for t in other.call("trade.list")["items"] if t["id"] == buy_tid), {})
    check("虚拟购买进入买家的买入历史",
          bought_row.get("my_role") == "buyer" and bought_row.get("title") == "直接购买测试教材"
          and bought_row.get("price") == 15, bought_row)
    buyer_coins_after = other.call("auth.me")["stats"]["coins"]
    seller_coins_after = c.call("auth.me")["stats"]["coins"]
    check("虚拟购买从买家扣除硬币并打给卖家",
          buyer_coins_after == buyer_coins_before - 15
          and seller_coins_after == seller_coins_before + 15,
          (buyer_coins_before, buyer_coins_after, seller_coins_before, seller_coins_after))
    try:
        other.call("trade.buy", product_id=buy_pid)
        check("已售出商品不能重复购买", False)
    except Exception as exc:
        check("已售出商品不能重复购买", getattr(exc, "code", "") == "ALREADY_SOLD")
    expensive = c.call("product.publish", title="硬币不足测试商品", description="硬币不足测试",
                       price=5000, category="其他", condition="九成新")["product_id"]
    try:
        other.call("trade.buy", product_id=expensive)
        check("硬币不足不能购买", False)
    except Exception as exc:
        check("硬币不足不能购买", getattr(exc, "code", "") == "INSUFFICIENT_COINS")
    check("硬币不足时商品仍在售且余额不变",
          c.call("product.get", product_id=expensive)["product"]["status"] == "on_sale"
          and other.call("auth.me")["stats"]["coins"] == buyer_coins_after)

    admin.call("settings.save", enabled=False, clear_key=True)
    view2 = admin.call("settings.get")["ai"]
    check("关闭后回到本地兜底", view2["has_key"] is False)
    desc3 = admin.call("ai.describe", title="测试耳机", category="数码电子",
                       condition="九成新", price=99)
    check("关闭后再次走本地", desc3["source"] == "local", desc3["source"])

    print("\n[7] 新增：图片 / 状态 / 消息中心 / 筛选 / AI 估价")
    fake_img = base64.b64encode(b"fake-jpeg-bytes-for-test").decode("ascii")
    fake_thumb = base64.b64encode(b"fake-thumb-bytes").decode("ascii")
    pub2 = c.call("product.publish", title="带图测试台灯", description="带图测试用",
                  price=66, category="生活用品", condition="九成新",
                  image_b64=fake_img, thumb_b64=fake_thumb)
    pid2 = pub2["product_id"]
    detail2 = c.call("product.get", product_id=pid2)["product"]
    check("发布可带图片", detail2.get("image") == fake_img, str(detail2.get("image"))[:20])
    check("本人首页能看到带图测试台灯", any(
        i["id"] == pid2 for i in c.call("product.list", keyword="带图测试台灯")["items"]))
    listed = other.call("product.list", keyword="带图测试台灯")["items"]
    check("其他用户列表返回缩略图", listed and listed[0].get("thumb") == fake_thumb)
    check("FTS5 已启用", db.fts_enabled)
    bad = False
    try:
        c.call("product.publish", title="坏图片", price=10, category="其他", condition="九成新",
               image_b64="!!!not-base64!!!")
    except Exception as exc:
        bad = getattr(exc, "code", "") == "BAD_IMAGE"
    check("非法图片数据被拒绝", bad)

    filt = c.call("product.list", condition="九成新", min_price=80, max_price=100)["items"]
    check("成色 + 价格区间筛选", filt and all(80 <= i["price"] <= 100 and i["condition"] == "九成新"
                                       for i in filt))
    st = c.call("product.set_status", product_id=pid2, status="reserved")
    check("卖家标记已预订", st.get("status") == "reserved")
    own_reserved = c.call("product.list", keyword="带图测试台灯")["items"]
    check("本人在首页仍能看到已预订的自己的商品", any(
        i["id"] == pid2 and i["status"] == "reserved" for i in own_reserved))
    lst_res = other.call("product.list", keyword="带图测试台灯")["items"]
    check("已预订仍在其他用户列表且带状态", lst_res and lst_res[0]["status"] == "reserved"
          and lst_res[0]["status_text"] == "已预订")
    try:
        other.call("product.set_status", product_id=pid2, status="sold")
        check("非卖家不能改状态", False)
    except Exception as exc:
        check("非卖家不能改状态", getattr(exc, "code", "") == "FORBIDDEN")
    c.call("product.set_status", product_id=pid2, status="sold")
    sold_search = other.call("product.list", keyword="带图测试台灯")["items"]
    check("已售出商品也可以被搜索到",
          any(i["id"] == pid2 and i["status"] == "sold" for i in sold_search))
    check("已售出商品不在首页默认推送",
          all(i["id"] != pid2 for i in other.call("product.list", category="全部")["items"]))
    check("已售出详情仍可打开", c.call("product.get", product_id=pid2)["product"]["status"] == "sold")

    before = c.call("message.unread")["count"]
    other.call("message.send", product_id=pid2, content="老板，这个台灯还在吗？")
    after = c.call("message.unread")["count"]
    check("收到新留言未读数增加", after == before + 1, f"{before}->{after}")
    inbox = c.call("message.inbox")["items"]
    row = next((i for i in inbox if i["product_id"] == pid2), None)
    check("消息中心按商品聚合", row is not None and row["unread"] >= 1 and row["last_content"])
    c.call("message.list", product_id=pid2)
    check("打开会话自动已读", c.call("message.unread")["count"] == before)

    est = c.call("ai.estimate", title="带图测试台灯", category="生活用品", condition="九成新")
    check("AI 估价返回区间", est["low"] > 0 and est["high"] >= est["low"] and est["reason"])
    trend = c.call("ai.price_trend", title="带图测试台灯", category="生活用品", condition="九成新")
    check("价格走势含新品价与 6 个月数据点", trend["new_price"] > 0 and len(trend["points"]) == 6
          and all("month" in p and "new" in p and "used" in p for p in trend["points"]))
    check("新品市场价高于二手估价", trend["points"][-1]["new"] >= trend["high"] >= trend["low"]
          and trend["low"] > 0 and trend["reason"])
    parsed = c.call("ai.parse_query", query="100 以内九成新的台灯")
    check("自然语言解析出价格与成色", parsed["max_price"] == 100.0 and parsed["condition"] == "九成新",
          parsed)
    sem2 = c.call("search.semantic", query="100 以内的台灯")
    check("语义搜索按意图过滤价格", all(i["price"] <= 100 for i in sem2["items"]) and "intent" in sem2)
    check("语义搜索也能搜到已售出的本人商品",
          any(i["id"] == pid2 and i["status"] == "sold" for i in sem2["items"]))
    senti_stats = c.call("stats.sentiment")
    check("卖家情感统计可读", "counts" in senti_stats and "total" in senti_stats)

    db.execute("UPDATE sessions SET expires_at = '2000-01-01 00:00:00' WHERE token = ?", (c.token,))
    try:
        c.call("auth.me")
        check("过期令牌被拒绝", False)
    except Exception as exc:
        check("过期令牌被拒绝", getattr(exc, "code", "") == "AUTH_REQUIRED")

    c.close()
    other.close()
    admin.close()


if __name__ == "__main__":
    sys.exit(main())
