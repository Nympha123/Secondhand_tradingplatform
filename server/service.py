"""业务逻辑层：把每个 action 映射到一个方法，负责校验、SQL 与权限判断。"""
import base64
import binascii
import re
import secrets
from common.protocol import ApiError
from server.ai import AIClient
from server.db import hash_password, verify_password

CATEGORIES = ["教材书籍", "数码电子", "生活用品", "运动器材", "服饰鞋包", "乐器文娱", "其他"]
CONDITIONS = ["全新", "九成新", "八成新", "七成新", "有使用痕迹"]
STATUSES = ["on_sale", "reserved", "sold"]
STATUS_TEXT = {"on_sale": "在售", "reserved": "已预订", "sold": "已售出"}
ADMIN_USERNAME = "100001"
SORTS = {"new": "p.created_at DESC, p.id DESC",
         "price_asc": "p.price ASC, p.id DESC",
         "price_desc": "p.price DESC, p.id DESC",
         "views_desc": "p.views DESC, p.id DESC"}

PRODUCT_SQL = """
SELECT p.*, u.nickname AS seller_nickname,
       (SELECT COUNT(*) FROM favorites f WHERE f.product_id = p.id) AS favorite_count,
       (SELECT COUNT(*) FROM messages m WHERE m.product_id = p.id) AS message_count,
       i.thumb AS thumb, i.mime AS image_mime
FROM products p JOIN users u ON u.id = p.seller_id
LEFT JOIN product_images i ON i.product_id = p.id
"""


def _parse_price_arg(value):
    """把可选的筛选参数转成 float；非法值当作未填。"""
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _like(keyword: str) -> str:
    escaped = keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _to_int(value, default: int, low: int, high: int) -> int:
    try:
        return max(low, min(high, int(value)))
    except (TypeError, ValueError):
        return default


def _user_public(row) -> dict:
    return {"id": row["id"], "username": row["username"],
            "nickname": row["nickname"], "avatar": row["avatar"] or "",
            "coins": _coin_view(row["coins"]),
            "is_admin": str(row["username"]) == ADMIN_USERNAME,
            "created_at": row["created_at"]}


def _coin_view(value):
    """硬币余额展示：整数不显示小数点，保留两位小数兼容小数价格。"""
    try:
        number = float(value or 0)
        return int(number) if number.is_integer() else round(number, 2)
    except (TypeError, ValueError):
        return 0


def _check_image_b64(value) -> str:
    """校验前端已压缩过的 JPEG（base64），空值表示不带图。"""
    if not value:
        return ""
    text = str(value).strip()
    if text.startswith("data:") and "," in text:
        text = text.split(",", 1)[1]
    try:
        raw = base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError):
        raise ApiError("BAD_IMAGE", "图片数据损坏，请重新选择")
    if len(raw) > 2_000_000:
        raise ApiError("BAD_IMAGE", "图片过大，请压缩后重试")
    return text


class Service:
    def __init__(self, db, ai, settings_store=None):
        self.db = db
        self.ai = ai
        self.store = settings_store
        self.actions = {
            "auth.register": self.register,
            "auth.login": self.login,
            "auth.logout": self.logout,
            "auth.me": self.me,
            "auth.change_password": self.change_password,
            "auth.set_avatar": self.set_avatar,
            "product.list": self.list_products,
            "product.get": self.get_product,
            "product.publish": self.publish_product,
            "product.mine": self.my_products,
            "product.delete": self.delete_product,
            "product.set_status": self.set_product_status,
            "favorite.toggle": self.toggle_favorite,
            "favorite.list": self.list_favorites,
            "message.list": self.list_messages,
            "message.send": self.send_message,
            "message.unread": self.unread_count,
            "message.inbox": self.message_inbox,
            "trade.list": self.list_trades,
            "trade.candidates": self.trade_candidates,
            "trade.create": self.create_trade,
            "trade.buy": self.buy_product,
            "trade.rate": self.rate_trade,
            "stats.sentiment": self.sentiment_stats,
            "search.semantic": self.semantic_search,
            "ai.describe": self.ai_describe,
            "ai.fill": self.ai_fill_product,
            "ai.assess": self.ai_assess_product,
            "ai.chat": self.ai_chat,
            "ai.sentiment": self.ai_sentiment,
            "ai.estimate": self.ai_estimate,
            "ai.price_trend": self.ai_price_trend,
            "ai.parse_query": self.ai_parse_query,
            "meta.info": self.meta_info,
            "settings.get": self.settings_get,
            "settings.save": self.settings_save,
            "settings.test": self.settings_test,
        }

    # ------------------------------------------------------------- 调度入口
    def dispatch(self, action: str, token, data: dict) -> dict:
        fn = self.actions.get(action)
        if fn is None:
            raise ApiError("UNKNOWN_ACTION", f"未知的操作：{action}")
        data = data if isinstance(data, dict) else {}
        ctx = {"user": self._user_by_token(token)}
        return fn(ctx, data)

    def _user_by_token(self, token):
        if not token:
            return None
        return self.db.query_one(
            "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token = ? AND (s.expires_at IS NULL OR s.expires_at > datetime('now','localtime'))",
            (token,),
        )

    @staticmethod
    def _require(ctx) -> dict:
        user = ctx.get("user")
        if not user:
            raise ApiError("AUTH_REQUIRED", "请先登录后再操作")
        return user

    # ------------------------------------------------------------------ 账号
    def _next_numeric_id(self) -> str:
        """系统分配数字 ID：100001 起，取已有纯数字用户名中最大者 +1。"""
        numeric = [int(r["username"]) for r in self.db.query("SELECT username FROM users")
                   if str(r["username"]).isdigit()]
        candidate = max([100000] + numeric) + 1
        while self.db.query_one("SELECT 1 FROM users WHERE username = ?", (str(candidate),)):
            candidate += 1
        return str(candidate)

    def register(self, ctx, d):
        """注册只需昵称 + 密码；登录用的数字 ID 由系统自动分配，不接受客户端指定。"""
        password = str(d.get("password", ""))
        nickname = str(d.get("nickname", "")).strip() or "同学"
        if len(password) < 6:
            raise ApiError("BAD_PASSWORD", "密码至少 6 位")
        if len(nickname) > 20:
            raise ApiError("BAD_NICKNAME", "昵称不能超过 20 个字符")
        username = self._next_numeric_id()
        salt, digest = hash_password(password)
        user_id = self.db.execute(
            "INSERT INTO users(username, password_salt, password_hash, nickname) VALUES(?,?,?,?)",
            (username, salt, digest, nickname),
        )
        return {"user": _user_public(self.db.query_one("SELECT * FROM users WHERE id = ?", (user_id,))),
                "assigned_id": username}

    def login(self, ctx, d):
        username = str(d.get("username", "")).strip()
        password = str(d.get("password", ""))
        row = self.db.query_one("SELECT * FROM users WHERE username = ?", (username,))
        if not row or not verify_password(password, row["password_salt"], row["password_hash"]):
            raise ApiError("AUTH_FAILED", "数字 ID 或密码不正确")
        token = secrets.token_hex(24)
        # 会话 7 天过期；顺手清理已过期的旧令牌
        self.db.execute("DELETE FROM sessions WHERE expires_at IS NOT NULL AND expires_at <= datetime('now','localtime')")
        self.db.execute(
            "INSERT INTO sessions(token, user_id, expires_at) VALUES(?,?, datetime('now','localtime','+7 days'))",
            (token, row["id"]))
        return {"token": token, "user": _user_public(row)}

    def logout(self, ctx, d):
        user = self._require(ctx)
        self.db.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))
        return {"ok": True}

    def _received_ratings(self, user_id):
        """用户收到的评分：卖家收到的买家评分 + 买家收到的卖家评分。"""
        rows = self.db.query(
            "SELECT buyer_rating AS score FROM transactions "
            "WHERE seller_id = ? AND buyer_rating IS NOT NULL "
            "UNION ALL SELECT seller_rating AS score FROM transactions "
            "WHERE buyer_id = ? AND seller_rating IS NOT NULL",
            (user_id, user_id))
        return [int(r["score"]) for r in rows if r["score"] is not None]

    def _credit_score(self, user, stats):
        """信誉分 0-100：初始默认 60 + 交易评分(≤20) + 成交笔数(≤10) + 发布(≤5) + 注册时长(≤5)。"""
        ratings = self._received_ratings(user["id"])
        if ratings:
            # 1 星=0，3 星=10，5 星=20；没有收到评分时不加分，新账号保持初始默认 60 分
            rating_bonus = round(20 * (sum(ratings) / len(ratings) - 1) / 4)
        else:
            rating_bonus = 0
        completed = self.db.query_one(
            "SELECT COUNT(*) AS n FROM transactions WHERE buyer_id = ? OR seller_id = ?",
            (user["id"], user["id"]))["n"]
        age = self.db.query_one(
            "SELECT CAST(julianday('now','localtime') - julianday(created_at) AS INTEGER) AS days "
            "FROM users WHERE id = ?", (user["id"],))
        days = max(0, int(age["days"] or 0)) if age else 0
        score = (60 + int(rating_bonus) + min(10, int(completed))
                 + min(5, int(stats.get("products", 0))) + min(5, days // 2))
        return max(0, min(100, int(score)))

    def me(self, ctx, d):
        user = self._require(ctx)
        stats = {
            "products": self.db.query_one(
                "SELECT COUNT(*) AS n FROM products WHERE seller_id = ?", (user["id"],))["n"],
            "favorites": self.db.query_one(
                "SELECT COUNT(*) AS n FROM favorites WHERE user_id = ?", (user["id"],))["n"],
            "messages": self.db.query_one(
                "SELECT COUNT(*) AS n FROM messages WHERE to_id = ?", (user["id"],))["n"],
            "trades": self.db.query_one(
                "SELECT COUNT(*) AS n FROM transactions WHERE buyer_id = ? OR seller_id = ?",
                (user["id"], user["id"]))["n"],
            "coins": _coin_view(user["coins"]),
        }
        ratings = self._received_ratings(user["id"])
        stats["rating_count"] = len(ratings)
        stats["rating_avg"] = round(sum(ratings) / len(ratings), 2) if ratings else 0
        stats["credit"] = self._credit_score(user, stats)
        return {"user": _user_public(user), "stats": stats}

    def set_avatar(self, ctx, d):
        """更换当前用户头像（JPEG/PNG 的 base64，客户端已裁剪为 256×256）。"""
        user = self._require(ctx)
        avatar = str(d.get("avatar") or "").strip()
        if avatar.startswith("data:") and "," in avatar:
            avatar = avatar.split(",", 1)[1]
        try:
            raw = base64.b64decode(avatar, validate=True)
        except (binascii.Error, ValueError):
            raise ApiError("BAD_AVATAR", "头像数据不合法")
        if not avatar or len(raw) > 1_000_000:
            raise ApiError("BAD_AVATAR", "头像过大，请重新选择")
        if not (raw.startswith(b"\xff\xd8") or raw.startswith(b"\x89PNG\r\n\x1a\n")):
            raise ApiError("BAD_AVATAR", "头像必须是常见图片格式")
        self.db.execute("UPDATE users SET avatar = ? WHERE id = ?", (avatar, user["id"]))
        return {"ok": True, "avatar": avatar}

    def change_password(self, ctx, d):
        user = self._require(ctx)
        old, new = str(d.get("old_password", "")), str(d.get("new_password", ""))
        if not verify_password(old, user["password_salt"], user["password_hash"]):
            raise ApiError("AUTH_FAILED", "原密码不正确")
        if len(new) < 6:
            raise ApiError("BAD_PASSWORD", "新密码至少 6 位")
        salt, digest = hash_password(new)
        self.db.execute("UPDATE users SET password_salt = ?, password_hash = ? WHERE id = ?",
                        (salt, digest, user["id"]))
        return {"ok": True}

    # ------------------------------------------------------------------ 商品
    def _keyword_clause(self, keyword, params):
        """关键词匹配：每个词都要命中（跨 标题/描述/标签/分类），≥3 字的词走 FTS5，其余走 LIKE。"""
        tokens = [t for t in keyword.split() if t]
        if not tokens:
            return "1=1"
        if self.db.fts_enabled and all(len(t) >= 3 for t in tokens):
            expr = " AND ".join('"' + t.replace('"', '""') + '"' for t in tokens)
            params.append(expr)
            return "p.id IN (SELECT rowid FROM products_fts WHERE products_fts MATCH ?)"
        parts = []
        for token in tokens:
            parts.append("(p.title LIKE ? ESCAPE '\\' OR p.description LIKE ? ESCAPE '\\' "
                         "OR p.tags LIKE ? ESCAPE '\\')")
            params += [_like(token)] * 3
        return "(" + " AND ".join(parts) + ")"

    def list_products(self, ctx, d):
        where, params = [], []
        category = str(d.get("category", "")).strip()
        keyword = str(d.get("keyword", "")).strip()
        # 首页只推送在售/已预订商品；但用户主动搜索（有关键词）时可搜到已售出商品。
        if not keyword:
            where.append("p.status != 'sold'")
        if category and category != "全部":
            where.append("p.category = ?")
            params.append(category)
        if keyword:
            where.append(self._keyword_clause(keyword, params))
        condition = str(d.get("condition", "")).strip()
        if condition and condition != "全部" and condition in CONDITIONS:
            where.append("p.condition = ?")
            params.append(condition)
        min_price = _parse_price_arg(d.get("min_price"))
        max_price = _parse_price_arg(d.get("max_price"))
        if min_price is not None:
            where.append("p.price >= ?")
            params.append(min_price)
        if max_price is not None:
            where.append("p.price <= ?")
            params.append(max_price)
        return self._page_products(ctx, where, params, d)

    def _page_products(self, ctx, where, params, d):
        clause = (" WHERE " + " AND ".join(where)) if where else ""
        page = _to_int(d.get("page", 1), 1, 1, 10_000)
        size = _to_int(d.get("size", 24), 24, 1, 60)
        sort = SORTS.get(str(d.get("sort", "new")), SORTS["new"])
        total = self.db.query_one("SELECT COUNT(*) AS n FROM products p" + clause, params)["n"]
        rows = self.db.query(PRODUCT_SQL + clause + f" ORDER BY {sort} LIMIT ? OFFSET ?",
                             params + [size, (page - 1) * size])
        items = [self._product_card(r) for r in rows]
        if ctx.get("user"):
            self._mark_favorites(ctx["user"]["id"], items)
        return {"items": items, "total": total, "page": page, "size": size}

    @staticmethod
    def _product_card(row):
        return {
            "id": row["id"], "title": row["title"], "price": row["price"],
            "category": row["category"], "condition": row["condition"],
            "status": row["status"], "views": row["views"], "created_at": row["created_at"],
            "seller_id": row["seller_id"], "seller_nickname": row["seller_nickname"],
            "favorite_count": row["favorite_count"], "message_count": row["message_count"],
            "thumb": row.get("thumb") or "",
            "has_image": bool(row.get("thumb")),
            "status_text": STATUS_TEXT.get(row["status"], row["status"]),
            "summary": (row["description"] or "")[:60],
        }

    def _mark_favorites(self, user_id, items):
        if not items:
            return
        ids = [it["id"] for it in items]
        marks = ",".join("?" * len(ids))
        rows = self.db.query(
            f"SELECT product_id FROM favorites WHERE user_id = ? AND product_id IN ({marks})",
            [user_id] + ids)
        favored = {r["product_id"] for r in rows}
        for it in items:
            it["favorited"] = it["id"] in favored

    def get_product(self, ctx, d):
        pid = int(d.get("product_id", 0) or 0)
        row = self.db.query_one(PRODUCT_SQL + " WHERE p.id = ?", (pid,))
        if not row:
            raise ApiError("NOT_FOUND", "商品不存在或已下架")
        self.db.execute("UPDATE products SET views = views + 1 WHERE id = ?", (pid,))
        row["views"] += 1
        product = self._product_card(row)
        product.update({
            "description": row["description"], "tags": row["tags"],
            "seller": {"id": row["seller_id"], "nickname": row["seller_nickname"]},
            "favorited": False,
        })
        image = self.db.query_one("SELECT data, mime FROM product_images WHERE product_id = ?", (pid,))
        product["image"] = image["data"] if image else ""
        product["image_mime"] = image["mime"] if image else ""
        user = ctx.get("user")
        if user:
            product["favorited"] = bool(self.db.query_one(
                "SELECT 1 FROM favorites WHERE user_id = ? AND product_id = ?", (user["id"], pid)))
            product["is_owner"] = user["id"] == row["seller_id"]
        else:
            product["is_owner"] = False
        return {"product": product}

    def publish_product(self, ctx, d):
        user = self._require(ctx)
        title = str(d.get("title", "")).strip()
        description = str(d.get("description", "")).strip()
        category = str(d.get("category", "")).strip()
        condition = str(d.get("condition", "九成新")).strip()
        tags = str(d.get("tags", "")).strip()[:120]
        try:
            price = round(float(d.get("price", 0)), 2)
        except (TypeError, ValueError):
            raise ApiError("BAD_PRICE", "价格格式不正确")
        if not (2 <= len(title) <= 40):
            raise ApiError("BAD_TITLE", "商品名称需 2~40 个字")
        if len(description) > 800:
            raise ApiError("BAD_DESC", "描述不能超过 800 字")
        if category not in CATEGORIES:
            raise ApiError("BAD_CATEGORY", "请选择正确的分类")
        if condition not in CONDITIONS:
            raise ApiError("BAD_CONDITION", "请选择正确的成色")
        if not (0 < price <= 100000):
            raise ApiError("BAD_PRICE", "价格需在 0~100000 元之间")
        image_b64 = _check_image_b64(d.get("image_b64"))
        thumb_b64 = _check_image_b64(d.get("thumb_b64")) if image_b64 else ""
        pid = self.db.execute(
            "INSERT INTO products(seller_id, title, description, price, category, condition, tags) "
            "VALUES(?,?,?,?,?,?,?)",
            (user["id"], title, description, price, category, condition, tags))
        if image_b64:
            self.db.execute(
                "INSERT OR REPLACE INTO product_images(product_id, mime, data, thumb) VALUES(?,?,?,?)",
                (pid, "image/jpeg", image_b64, thumb_b64))
        return {"product_id": pid}

    def my_products(self, ctx, d):
        user = self._require(ctx)
        rows = self.db.query(PRODUCT_SQL + " WHERE p.seller_id = ? ORDER BY p.id DESC", (user["id"],))
        return {"items": [self._product_card(r) for r in rows]}

    def delete_product(self, ctx, d):
        user = self._require(ctx)
        pid = int(d.get("product_id", 0) or 0)
        row = self.db.query_one("SELECT seller_id FROM products WHERE id = ?", (pid,))
        if not row:
            raise ApiError("NOT_FOUND", "商品不存在")
        if row["seller_id"] != user["id"]:
            raise ApiError("FORBIDDEN", "只能删除自己发布的商品")
        self.db.execute("DELETE FROM products WHERE id = ?", (pid,))
        return {"ok": True}

    def set_product_status(self, ctx, d):
        """卖家标记商品状态：在售 / 已预订 / 已售出。"""
        user = self._require(ctx)
        pid = int(d.get("product_id", 0) or 0)
        status = str(d.get("status", "")).strip()
        if status not in STATUSES:
            raise ApiError("BAD_STATUS", "商品状态不合法")
        row = self.db.query_one("SELECT seller_id FROM products WHERE id = ?", (pid,))
        if not row:
            raise ApiError("NOT_FOUND", "商品不存在")
        if row["seller_id"] != user["id"]:
            raise ApiError("FORBIDDEN", "只能修改自己发布的商品")
        self.db.execute("UPDATE products SET status = ? WHERE id = ?", (status, pid))
        return {"status": status, "status_text": STATUS_TEXT[status]}

    # ------------------------------------------------------------ 收藏 / 留言
    def toggle_favorite(self, ctx, d):
        user = self._require(ctx)
        pid = int(d.get("product_id", 0) or 0)
        if not self.db.query_one("SELECT 1 FROM products WHERE id = ?", (pid,)):
            raise ApiError("NOT_FOUND", "商品不存在")
        exists = self.db.query_one(
            "SELECT 1 FROM favorites WHERE user_id = ? AND product_id = ?", (user["id"], pid))
        if exists:
            self.db.execute("DELETE FROM favorites WHERE user_id = ? AND product_id = ?",
                            (user["id"], pid))
            return {"favorited": False}
        self.db.execute("INSERT INTO favorites(user_id, product_id) VALUES(?,?)", (user["id"], pid))
        return {"favorited": True}

    def list_favorites(self, ctx, d):
        user = self._require(ctx)
        rows = self.db.query(
            PRODUCT_SQL + " JOIN favorites f ON f.product_id = p.id AND f.user_id = ? "
            "ORDER BY f.created_at DESC", (user["id"],))
        items = [self._product_card(r) for r in rows]
        for it in items:
            it["favorited"] = True
        return {"items": items}

    def list_messages(self, ctx, d):
        user = self._require(ctx)
        pid = int(d.get("product_id", 0) or 0)
        rows = self.db.query(
            "SELECT m.*, u.nickname AS from_nickname FROM messages m "
            "JOIN users u ON u.id = m.from_id WHERE m.product_id = ? ORDER BY m.id",
            (pid,))
        # 打开会话即视为已读：把发给我的未读标成已读
        self.db.execute(
            "UPDATE messages SET is_read = 1 WHERE product_id = ? AND to_id = ? AND is_read = 0",
            (pid, user["id"]))
        return {"items": [{"id": r["id"], "from_id": r["from_id"],
                           "from_nickname": r["from_nickname"], "content": r["content"],
                           "sentiment": r["sentiment"], "created_at": r["created_at"],
                           "mine": r["from_id"] == user["id"]} for r in rows]}

    def unread_count(self, ctx, d):
        user = self._require(ctx)
        row = self.db.query_one(
            "SELECT COUNT(*) AS n FROM messages WHERE to_id = ? AND is_read = 0", (user["id"],))
        return {"count": row["n"]}

    def message_inbox(self, ctx, d):
        """按商品聚合的会话列表：最后一条、未读数、对方昵称。"""
        user = self._require(ctx)
        uid = user["id"]
        rows = self.db.query(
            "SELECT m.product_id, p.title, p.status, MAX(m.id) AS last_id, "
            "SUM(CASE WHEN m.to_id = ? AND m.is_read = 0 THEN 1 ELSE 0 END) AS unread "
            "FROM messages m JOIN products p ON p.id = m.product_id "
            "WHERE m.to_id = ? OR m.from_id = ? GROUP BY m.product_id ORDER BY last_id DESC",
            (uid, uid, uid))
        items = []
        for r in rows:
            last = self.db.query_one(
                "SELECT m.content, m.created_at, m.from_id, u.nickname AS from_nickname "
                "FROM messages m JOIN users u ON u.id = m.from_id WHERE m.id = ?", (r["last_id"],))
            img = self.db.query_one(
                "SELECT thumb FROM product_images WHERE product_id = ?", (r["product_id"],))
            items.append({
                "product_id": r["product_id"], "title": r["title"],
                "status": r["status"], "status_text": STATUS_TEXT.get(r["status"], r["status"]),
                "unread": r["unread"] or 0,
                "last_content": last["content"] if last else "",
                "last_time": last["created_at"] if last else "",
                "last_from": last["from_nickname"] if last else "",
                "last_is_mine": bool(last and last["from_id"] == uid),
                "thumb": (img or {}).get("thumb", ""),
            })
        return {"items": items, "unread": sum(i["unread"] for i in items)}

    def send_message(self, ctx, d):
        user = self._require(ctx)
        pid = int(d.get("product_id", 0) or 0)
        content = str(d.get("content", "")).strip()
        if not content:
            raise ApiError("BAD_MESSAGE", "留言内容不能为空")
        if len(content) > 300:
            raise ApiError("BAD_MESSAGE", "留言不能超过 300 字")
        product = self.db.query_one("SELECT * FROM products WHERE id = ?", (pid,))
        if not product:
            raise ApiError("NOT_FOUND", "商品不存在")
        if user["id"] != product["seller_id"]:
            to_id = product["seller_id"]
        else:
            last = self.db.query_one(
                "SELECT from_id FROM messages WHERE product_id = ? AND from_id != ? "
                "ORDER BY id DESC LIMIT 1", (pid, product["seller_id"]))
            if not last:
                raise ApiError("BAD_REQUEST", "还没有人给这件商品留言，暂时无法回复")
            to_id = last["from_id"]
        label, score, _ = self.ai.sentiment(content)
        self.db.execute(
            "INSERT INTO messages(product_id, from_id, to_id, content, sentiment) VALUES(?,?,?,?,?)",
            (pid, user["id"], to_id, content, label))
        return {"sentiment": {"label": label, "score": score}}

    # ------------------------------------------------------------- 检索 / AI
    def semantic_search(self, ctx, d):
        query = str(d.get("query", "")).strip()
        if not query:
            raise ApiError("BAD_REQUEST", "请输入搜索内容")
        intent = self.ai.parse_query(query) or {}
        keywords = str(intent.get("keywords") or "").strip() or query
        # 语义搜索属于主动搜索，已售出的商品也要能搜到并展示售出状态。
        where = []
        params = []
        where.append(self._keyword_clause(keywords, params))
        if intent.get("category"):
            where.append("p.category = ?")
            params.append(intent["category"])
        if intent.get("condition"):
            where.append("p.condition = ?")
            params.append(intent["condition"])
        min_price = intent.get("min_price")
        max_price = intent.get("max_price")
        if min_price is not None:
            where.append("p.price >= ?")
            params.append(float(min_price))
        if max_price is not None:
            where.append("p.price <= ?")
            params.append(float(max_price))
        candidates = self.db.query(PRODUCT_SQL + " WHERE " + " AND ".join(where) +
                                   " ORDER BY p.id DESC LIMIT 40", params)
        items = [self._product_card(r) for r in candidates]
        ranked_ids = self.ai.rerank(query, items) if items else None
        source = "keywords"
        if ranked_ids is not None:
            source = "ai"
            by_id = {it["id"]: it for it in items}
            items = [by_id[i] for i in ranked_ids if i in by_id]
        if ctx.get("user"):
            self._mark_favorites(ctx["user"]["id"], items)
        return {"items": items, "source": source, "query": query, "intent": intent}

    def ai_estimate(self, ctx, d):
        self._require(ctx)
        title = str(d.get("title", "")).strip()
        if not title:
            raise ApiError("BAD_REQUEST", "请先填写商品名称")
        category = str(d.get("category", "其他")).strip()
        condition = str(d.get("condition", "九成新")).strip()
        description = str(d.get("description", ""))[:300]
        market = [r["price"] for r in self.db.query(
            "SELECT price FROM products WHERE category = ? AND status != 'sold' ORDER BY id DESC LIMIT 30",
            (category,))]
        low, high, reason, source = self.ai.estimate_price(
            title, category, condition, description, market)
        return {"low": low, "high": high, "reason": reason, "source": source}

    def ai_price_trend(self, ctx, d):
        """新品市场价 + 本商品估价近 6 个月走势（估算示意）。"""
        self._require(ctx)
        title = str(d.get("title", "")).strip()
        if not title:
            raise ApiError("BAD_REQUEST", "请先填写商品名称")
        category = str(d.get("category", "其他")).strip()
        condition = str(d.get("condition", "九成新")).strip()
        description = str(d.get("description", ""))[:300]
        market = [r["price"] for r in self.db.query(
            "SELECT price FROM products WHERE category = ? AND status != 'sold' ORDER BY id DESC LIMIT 30",
            (category,))]
        data, source = self.ai.price_trend(title, category, condition, description, market)
        low, high, reason, est_src = self.ai.estimate_price(
            title, category, condition, description, market)
        data = dict(data)
        # 统一月份标签为“最近 6 个月”，避免模型自由发挥的月份对不上
        try:
            from datetime import datetime
            now = datetime.now()
            labels = []
            for i in range(5, -1, -1):
                m = now.month - i
                y = now.year
                while m <= 0:
                    m += 12
                    y -= 1
                labels.append(f"{m}月")
            points = [dict(pt) for pt in (data.get("points") or [])]
            for i, pt in enumerate(points[:6]):
                pt["month"] = labels[i]
            data["points"] = points
        except Exception:  # noqa: BLE001
            pass
        data.update({"source": source, "low": low, "high": high,
                     "reason": reason, "estimate_source": est_src})
        return data

    def ai_parse_query(self, ctx, d):
        query = str(d.get("query", "")).strip()
        if not query:
            raise ApiError("BAD_REQUEST", "请输入搜索内容")
        return self.ai.parse_query(query)

    # ------------------------------------------------------------ 交易历史 / 评分
    def list_trades(self, ctx, d):
        """当前用户作为买家或卖家的全部成交记录。"""
        user = self._require(ctx)
        uid = user["id"]
        rows = self.db.query(
            "SELECT t.*, b.nickname AS buyer_nickname, b.username AS buyer_username, "
            "s.nickname AS seller_nickname, s.username AS seller_username "
            "FROM transactions t JOIN users b ON b.id = t.buyer_id "
            "JOIN users s ON s.id = t.seller_id "
            "WHERE t.buyer_id = ? OR t.seller_id = ? ORDER BY t.id DESC",
            (uid, uid))
        items = []
        for r in rows:
            is_buyer = r["buyer_id"] == uid
            my_rating = r["buyer_rating"] if is_buyer else r["seller_rating"]
            other_rating = r["seller_rating"] if is_buyer else r["buyer_rating"]
            counterpart = ({"id": r["seller_id"], "nickname": r["seller_nickname"],
                            "username": r["seller_username"]} if is_buyer else
                           {"id": r["buyer_id"], "nickname": r["buyer_nickname"],
                            "username": r["buyer_username"]})
            items.append({
                "id": r["id"], "product_id": r["product_id"], "title": r["title"],
                "price": r["price"], "thumb": r["thumb"] or "", "created_at": r["created_at"],
                "buyer_id": r["buyer_id"], "seller_id": r["seller_id"],
                "my_role": "buyer" if is_buyer else "seller",
                "counterpart": counterpart,
                "my_rating": int(my_rating) if my_rating is not None else 0,
                "other_rating": int(other_rating) if other_rating is not None else 0,
            })
        return {"items": items}

    def trade_candidates(self, ctx, d):
        """卖家标记售出时可选的买家：留言过或收藏过该商品的用户。"""
        user = self._require(ctx)
        pid = int(d.get("product_id", 0) or 0)
        product = self.db.query_one("SELECT seller_id FROM products WHERE id = ?", (pid,))
        if not product:
            raise ApiError("NOT_FOUND", "商品不存在")
        if product["seller_id"] != user["id"]:
            raise ApiError("FORBIDDEN", "只有卖家可以选择成交买家")
        rows = self.db.query(
            "SELECT u.id, u.username, u.nickname, "
            "(SELECT COUNT(*) FROM messages m WHERE m.product_id = ? AND m.from_id = u.id) AS message_count, "
            "(SELECT COUNT(*) FROM favorites f WHERE f.product_id = ? AND f.user_id = u.id) AS favorite_count "
            "FROM users u WHERE u.id != ? AND ("
            "EXISTS(SELECT 1 FROM messages m WHERE m.product_id = ? AND m.from_id = u.id) "
            "OR EXISTS(SELECT 1 FROM favorites f WHERE f.product_id = ? AND f.user_id = u.id)) "
            "ORDER BY message_count DESC, favorite_count DESC, u.id DESC",
            (pid, pid, user["id"], pid, pid))
        return {"items": rows}

    def create_trade(self, ctx, d):
        """登记一次成交：设置商品为已售出，并给买卖双方留下一条交易历史。"""
        user = self._require(ctx)
        pid = _to_int(d.get("product_id"), 0, 0, 10 ** 9)
        buyer_id = _to_int(d.get("buyer_id"), 0, 0, 10 ** 9)
        product = self.db.query_one(
            "SELECT p.id, p.seller_id, p.status, p.title, p.price, i.thumb "
            "FROM products p LEFT JOIN product_images i ON i.product_id = p.id WHERE p.id = ?",
            (pid,))
        if not product:
            raise ApiError("NOT_FOUND", "商品不存在")
        if product["seller_id"] != user["id"]:
            raise ApiError("FORBIDDEN", "只能登记自己商品的成交")
        buyer = self.db.query_one("SELECT id, nickname FROM users WHERE id = ?", (buyer_id,))
        if not buyer:
            raise ApiError("NOT_FOUND", "买家不存在，请检查买家数字 ID")
        if buyer_id == user["id"]:
            raise ApiError("BAD_BUYER", "不能选择自己作为买家")
        if product["status"] == "sold" and self.db.query_one(
                "SELECT 1 FROM transactions WHERE product_id = ?", (pid,)):
            raise ApiError("ALREADY_SOLD", "该商品已经登记过成交记录")
        with self.db.transaction() as conn:
            cur = conn.execute(
                "INSERT INTO transactions(product_id, seller_id, buyer_id, title, price, thumb) "
                "VALUES(?,?,?,?,?,?)",
                (pid, user["id"], buyer_id, product["title"], product["price"], product["thumb"] or ""))
            tid = cur.lastrowid
            conn.execute("UPDATE products SET status = 'sold' WHERE id = ?", (pid,))
        return {"ok": True, "transaction_id": int(tid), "buyer_id": buyer_id,
                "status": "sold", "status_text": STATUS_TEXT["sold"]}

    def buy_product(self, ctx, d):
        """买家虚拟下单支付：把在售商品标记已售出并生成一条交易历史。"""
        user = self._require(ctx)
        pid = _to_int(d.get("product_id"), 0, 0, 10 ** 9)
        product = self.db.query_one(
            "SELECT p.id, p.seller_id, p.status, p.title, p.price, i.thumb "
            "FROM products p LEFT JOIN product_images i ON i.product_id = p.id WHERE p.id = ?",
            (pid,))
        if not product:
            raise ApiError("NOT_FOUND", "商品不存在")
        if product["seller_id"] == user["id"]:
            raise ApiError("OWN_PRODUCT", "不能购买自己发布的商品")
        if product["status"] == "sold":
            raise ApiError("ALREADY_SOLD", "商品已售出")
        if product["status"] != "on_sale":
            raise ApiError("NOT_AVAILABLE", "商品已被预订，暂时不能购买")
        with self.db.transaction() as conn:
            cur = conn.execute(
                "UPDATE products SET status = 'sold' WHERE id = ? AND status = 'on_sale'", (pid,))
            if cur.rowcount != 1:
                raise ApiError("ALREADY_SOLD", "手慢了，商品刚刚被其他人买走")
            price = product["price"]
            cur = conn.execute(
                "UPDATE users SET coins = coins - ? WHERE id = ? AND coins >= ?",
                (price, user["id"], price))
            if cur.rowcount != 1:
                balance = conn.execute("SELECT coins FROM users WHERE id = ?",
                                       (user["id"],)).fetchone()[0]
                raise ApiError(
                    "INSUFFICIENT_COINS",
                    f"硬币不足，需要 {_coin_view(price)} 硬币，当前 {_coin_view(balance)} 硬币")
            conn.execute("UPDATE users SET coins = coins + ? WHERE id = ?",
                         (price, product["seller_id"]))
            cur = conn.execute(
                "INSERT INTO transactions(product_id, seller_id, buyer_id, title, price, thumb) "
                "VALUES(?,?,?,?,?,?)",
                (pid, product["seller_id"], user["id"], product["title"], product["price"],
                 product["thumb"] or ""))
            tid = cur.lastrowid
        return {"ok": True, "transaction_id": int(tid), "buyer_id": user["id"],
                "price": product["price"], "status": "sold", "status_text": STATUS_TEXT["sold"]}

    def rate_trade(self, ctx, d):
        """交易的一方给本次交易打 1-5 星；买家评分计入卖家信誉，卖家评分计入买家信誉。"""
        user = self._require(ctx)
        tid = int(d.get("transaction_id", 0) or 0)
        try:
            rating = int(d.get("rating", 0))
        except (TypeError, ValueError):
            rating = 0
        if not 1 <= rating <= 5:
            raise ApiError("BAD_RATING", "评分必须是 1 到 5 星")
        trade = self.db.query_one("SELECT * FROM transactions WHERE id = ?", (tid,))
        if not trade:
            raise ApiError("NOT_FOUND", "交易记录不存在")
        if user["id"] == trade["buyer_id"]:
            column = "buyer_rating"
            role = "buyer"
        elif user["id"] == trade["seller_id"]:
            column = "seller_rating"
            role = "seller"
        else:
            raise ApiError("FORBIDDEN", "不能评价不属于自己的交易")
        if trade[column] is not None:
            raise ApiError("ALREADY_RATED", "这笔交易你已经评过分了")
        self.db.execute(f"UPDATE transactions SET {column} = ? WHERE id = ?", (rating, tid))
        return {"ok": True, "transaction_id": tid, "rating": rating, "my_role": role}

    def sentiment_stats(self, ctx, d):
        """卖家看板：自己收到的留言中的情感分布。"""
        user = self._require(ctx)
        rows = self.db.query(
            "SELECT sentiment, COUNT(*) AS n FROM messages WHERE to_id = ? GROUP BY sentiment",
            (user["id"],))
        counts = {"正面": 0, "中性": 0, "负面": 0}
        for r in rows:
            if r["sentiment"] in counts:
                counts[r["sentiment"]] = r["n"]
        return {"total": sum(counts.values()), "counts": counts}

    def ai_describe(self, ctx, d):
        self._require(ctx)
        title = str(d.get("title", "")).strip()
        if not title:
            raise ApiError("BAD_REQUEST", "请先填写商品名称")
        text, source = self.ai.generate_description(
            title, str(d.get("category", "其他")), str(d.get("condition", "九成新")),
            d.get("price", 0))
        return {"description": text, "source": source}

    def ai_fill_product(self, ctx, d):
        """AI 填写发布表单：根据名称/分类/成色一次补全价格、标签和介绍。"""
        self._require(ctx)
        title = str(d.get("title", "")).strip()
        if not title:
            raise ApiError("BAD_REQUEST", "请先填写商品名称")
        category = str(d.get("category", "其他")).strip() or "其他"
        condition = str(d.get("condition", "九成新")).strip() or "九成新"
        data, source = self.ai.suggest_listing(title, category, condition)
        return {"price": data["price"], "tags": data["tags"],
                "description": data["description"], "source": source}

    def ai_assess_product(self, ctx, d):
        """商品详情 AI 评估：读取商品图片与卖家介绍，生成一段总结。"""
        pid = int(d.get("product_id", 0) or 0)
        row = self.db.query_one(PRODUCT_SQL + " WHERE p.id = ?", (pid,))
        if not row:
            raise ApiError("NOT_FOUND", "商品不存在或已下架")
        image = self.db.query_one(
            "SELECT data, mime FROM product_images WHERE product_id = ?", (pid,))
        summary, source, saw_image, note = self.ai.assess_product(
            row["title"], row["category"], row["condition"], row["price"],
            row["description"] or "",
            image["data"] if image else "", image["mime"] if image else "image/jpeg")
        return {"summary": summary, "source": source, "saw_image": bool(saw_image),
                "note": note}

    def ai_chat(self, ctx, d):
        self._require(ctx)
        question = str(d.get("question", "")).strip()
        if not question:
            raise ApiError("BAD_REQUEST", "请输入问题")
        context = ""
        pid = int(d.get("product_id", 0) or 0)
        if pid:
            p = self.db.query_one("SELECT title, price, category, condition FROM products WHERE id = ?",
                                  (pid,))
            if p:
                context = f"{p['title']}，{p['condition']}，{p['price']:g} 元，分类{p['category']}"
        # 多轮上下文：前端带入最近对话，只接受 user/assistant 两种角色并截断长度
        history = []
        raw_history = d.get("history")
        if isinstance(raw_history, list):
            for item in raw_history[-12:]:
                if not isinstance(item, dict):
                    continue
                role = str(item.get("role") or "").strip()
                content = str(item.get("content") or "").strip()
                if role in ("user", "assistant") and content:
                    history.append({"role": role, "content": content[:1200]})
        answer, source = self.ai.answer_question(question, context, history=history)
        return {"answer": answer, "source": source}

    def ai_sentiment(self, ctx, d):
        self._require(ctx)
        text = str(d.get("text", "")).strip()
        if not text:
            raise ApiError("BAD_REQUEST", "请输入要分析的文本")
        label, score, source = self.ai.sentiment(text)
        return {"label": label, "score": score, "source": source}

    # ------------------------------------------------------------ 运行期设置
    @staticmethod
    def _is_admin(user) -> bool:
        """账号 100001 是管理员，负责维护服务器级 AI 配置。"""
        return bool(user) and str(user.get("username", "")) == ADMIN_USERNAME

    def _require_admin(self, ctx) -> dict:
        user = self._require(ctx)
        if not self._is_admin(user):
            raise ApiError("FORBIDDEN", "只有管理员（账号 100001）可以修改 AI 设置")
        return user

    def settings_get(self, ctx, d):
        user = self._require(ctx)
        if self.store is None:
            raise ApiError("SERVER_ERROR", "服务器未启用设置模块")
        view = self.store.public_view()
        view["is_admin"] = self._is_admin(user)
        view["role"] = "管理员" if self._is_admin(user) else "普通用户"
        view["effective"] = bool(self.ai.available)
        view["provider"] = self._provider_of(view["base_url"])
        return {"ai": view}

    @staticmethod
    def _provider_of(base_url: str) -> str:
        url = (base_url or "").lower()
        if "deepseek" in url:
            return "deepseek"
        if "dashscope" in url:
            return "dashscope"
        if "moonshot" in url:
            return "moonshot"
        if "openai" in url:
            return "openai"
        if "11434" in url or "ollama" in url:
            return "ollama"
        return "custom"

    def _validate_ai_patch(self, d) -> dict:
        patch = {}
        if "enabled" in d:
            patch["enabled"] = bool(d.get("enabled"))
        if "base_url" in d:
            url = str(d.get("base_url") or "").strip().rstrip("/")
            if not url.startswith(("http://", "https://")):
                raise ApiError("BAD_URL", "接口地址需以 http:// 或 https:// 开头")
            if len(url) > 200:
                raise ApiError("BAD_URL", "接口地址过长")
            patch["base_url"] = url
        if "model" in d:
            model = str(d.get("model") or "").strip()
            if not (1 <= len(model) <= 64):
                raise ApiError("BAD_MODEL", "模型名称长度需在 1~64 个字符之间")
            patch["model"] = model
        if "timeout" in d:
            try:
                timeout = int(d.get("timeout"))
            except (TypeError, ValueError):
                raise ApiError("BAD_TIMEOUT", "超时时间必须是整数秒")
            if not 5 <= timeout <= 180:
                raise ApiError("BAD_TIMEOUT", "超时时间需在 5~180 秒之间")
            patch["timeout"] = timeout
        if d.get("clear_key"):
            patch["api_key"] = ""
        else:
            key = str(d.get("api_key") or "").strip()
            if key:
                if len(key) < 8:
                    raise ApiError("BAD_KEY", "API Key 看起来不完整，请检查后重试")
                patch["api_key"] = key
        return patch

    def settings_save(self, ctx, d):
        self._require_admin(ctx)
        if self.store is None:
            raise ApiError("SERVER_ERROR", "服务器未启用设置模块")
        cfg = self.store.save_ai(self._validate_ai_patch(d))
        # 热加载：直接换掉 Service 持有的 AIClient，下一次请求立即生效
        self.ai = AIClient({"ai": cfg})
        view = self.store.public_view()
        view["effective"] = self.ai.available
        view["provider"] = self._provider_of(view["base_url"])
        view["is_admin"] = True
        view["role"] = "管理员"
        return {"ok": True, "ai": view}

    def settings_test(self, ctx, d):
        self._require_admin(ctx)
        if self.store is None:
            raise ApiError("SERVER_ERROR", "服务器未启用设置模块")
        cfg = self.store.get_ai()
        for key in ("base_url", "model", "timeout"):
            if d.get(key):
                patch = self._validate_ai_patch({key: d[key]})
                cfg.update(patch)
        key = str(d.get("api_key") or "").strip()
        if key:
            cfg["api_key"] = key
        cfg["enabled"] = True
        if not cfg["api_key"]:
            raise ApiError("BAD_KEY", "请先填写 API Key 再测试")
        client = AIClient({"ai": cfg})
        reply, cost_ms = client.ping()
        if reply is None:
            raise ApiError("AI_UNREACHABLE",
                           f"连接失败（{cost_ms} ms）：请检查接口地址、模型名和 Key 是否正确")
        return {"ok": True, "latency_ms": cost_ms, "reply": reply[:80],
                "model": cfg["model"], "base_url": cfg["base_url"]}

    def meta_info(self, ctx, d):
        return {"categories": CATEGORIES, "conditions": CONDITIONS,
                "ai_ready": self.ai.available}
