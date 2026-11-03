"""业务逻辑层：把每个 action 映射到一个方法，负责校验、SQL 与权限判断。"""
import secrets
from common.protocol import ApiError
from server.ai import AIClient
from server.db import hash_password, verify_password

CATEGORIES = ["教材书籍", "数码电子", "生活用品", "运动器材", "服饰鞋包", "乐器文娱", "其他"]
CONDITIONS = ["全新", "九成新", "八成新", "七成新", "有使用痕迹"]
SORTS = {"new": "p.created_at DESC, p.id DESC",
         "price_asc": "p.price ASC, p.id DESC",
         "price_desc": "p.price DESC, p.id DESC"}

PRODUCT_SQL = """
SELECT p.*, u.nickname AS seller_nickname,
       (SELECT COUNT(*) FROM favorites f WHERE f.product_id = p.id) AS favorite_count
FROM products p JOIN users u ON u.id = p.seller_id
"""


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
            "nickname": row["nickname"], "created_at": row["created_at"]}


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
            "product.list": self.list_products,
            "product.get": self.get_product,
            "product.publish": self.publish_product,
            "product.mine": self.my_products,
            "product.delete": self.delete_product,
            "favorite.toggle": self.toggle_favorite,
            "favorite.list": self.list_favorites,
            "message.list": self.list_messages,
            "message.send": self.send_message,
            "search.semantic": self.semantic_search,
            "ai.describe": self.ai_describe,
            "ai.chat": self.ai_chat,
            "ai.sentiment": self.ai_sentiment,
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
            "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token = ?",
            (token,),
        )

    @staticmethod
    def _require(ctx) -> dict:
        user = ctx.get("user")
        if not user:
            raise ApiError("AUTH_REQUIRED", "请先登录后再操作")
        return user

    # ------------------------------------------------------------------ 账号
    def register(self, ctx, d):
        username = str(d.get("username", "")).strip()
        password = str(d.get("password", ""))
        nickname = str(d.get("nickname", "")).strip() or username
        if not (3 <= len(username) <= 20) or not username.replace("_", "").isalnum():
            raise ApiError("BAD_USERNAME", "用户名需为 3~20 位字母、数字或下划线")
        if len(password) < 6:
            raise ApiError("BAD_PASSWORD", "密码至少 6 位")
        if len(nickname) > 20:
            raise ApiError("BAD_NICKNAME", "昵称不能超过 20 个字符")
        if self.db.query_one("SELECT id FROM users WHERE username = ?", (username,)):
            raise ApiError("CONFLICT", "该用户名已被注册")
        salt, digest = hash_password(password)
        user_id = self.db.execute(
            "INSERT INTO users(username, password_salt, password_hash, nickname) VALUES(?,?,?,?)",
            (username, salt, digest, nickname),
        )
        return {"user": _user_public(self.db.query_one("SELECT * FROM users WHERE id = ?", (user_id,)))}

    def login(self, ctx, d):
        username = str(d.get("username", "")).strip()
        password = str(d.get("password", ""))
        row = self.db.query_one("SELECT * FROM users WHERE username = ?", (username,))
        if not row or not verify_password(password, row["password_salt"], row["password_hash"]):
            raise ApiError("AUTH_FAILED", "用户名或密码不正确")
        token = secrets.token_hex(24)
        self.db.execute("INSERT INTO sessions(token, user_id) VALUES(?,?)", (token, row["id"]))
        return {"token": token, "user": _user_public(row)}

    def logout(self, ctx, d):
        user = self._require(ctx)
        self.db.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))
        return {"ok": True}

    def me(self, ctx, d):
        user = self._require(ctx)
        stats = {
            "products": self.db.query_one(
                "SELECT COUNT(*) AS n FROM products WHERE seller_id = ?", (user["id"],))["n"],
            "favorites": self.db.query_one(
                "SELECT COUNT(*) AS n FROM favorites WHERE user_id = ?", (user["id"],))["n"],
            "messages": self.db.query_one(
                "SELECT COUNT(*) AS n FROM messages WHERE to_id = ?", (user["id"],))["n"],
        }
        return {"user": _user_public(user), "stats": stats}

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
    def list_products(self, ctx, d):
        where, params = ["p.status = 'on_sale'"], []
        category = str(d.get("category", "")).strip()
        keyword = str(d.get("keyword", "")).strip()
        if category and category != "全部":
            where.append("p.category = ?")
            params.append(category)
        if keyword:
            where.append("(p.title LIKE ? ESCAPE '\\' OR p.description LIKE ? ESCAPE '\\' "
                         "OR p.tags LIKE ? ESCAPE '\\')")
            params += [_like(keyword)] * 3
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
            "favorite_count": row["favorite_count"],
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
        pid = self.db.execute(
            "INSERT INTO products(seller_id, title, description, price, category, condition, tags) "
            "VALUES(?,?,?,?,?,?,?)",
            (user["id"], title, description, price, category, condition, tags))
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
        return {"items": [{"id": r["id"], "from_id": r["from_id"],
                           "from_nickname": r["from_nickname"], "content": r["content"],
                           "sentiment": r["sentiment"], "created_at": r["created_at"],
                           "mine": r["from_id"] == user["id"]} for r in rows]}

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
        tokens = [_like(t) for t in query.replace("，", " ").split() if t]
        if not tokens:
            tokens = [_like(query)]
        where = ["p.status = 'on_sale'"]
        params = []
        clause = " OR ".join(["p.title LIKE ? ESCAPE '\\' OR p.description LIKE ? ESCAPE '\\' "
                              "OR p.tags LIKE ? ESCAPE '\\'"] * len(tokens))
        for t in tokens:
            params += [t, t, t]
        where.append("(" + clause + ")")
        candidates = self.db.query(PRODUCT_SQL + " WHERE " + " AND ".join(where) +
                                   " ORDER BY p.id DESC LIMIT 40", params)
        items = [self._product_card(r) for r in candidates]
        ranked_ids = self.ai.rerank(query, items)
        source = "keywords"
        if ranked_ids is not None:
            source = "ai"
            by_id = {it["id"]: it for it in items}
            items = [by_id[i] for i in ranked_ids if i in by_id]
        if ctx.get("user"):
            self._mark_favorites(ctx["user"]["id"], items)
        return {"items": items, "source": source, "query": query}

    def ai_describe(self, ctx, d):
        self._require(ctx)
        title = str(d.get("title", "")).strip()
        if not title:
            raise ApiError("BAD_REQUEST", "请先填写商品名称")
        text, source = self.ai.generate_description(
            title, str(d.get("category", "其他")), str(d.get("condition", "九成新")),
            d.get("price", 0))
        return {"description": text, "source": source}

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
        answer, source = self.ai.answer_question(question, context)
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
        """第一个注册的账号（id=1）作为管理员，负责维护服务器级的 AI 配置。"""
        return bool(user) and user["id"] == 1

    def _require_admin(self, ctx) -> dict:
        user = self._require(ctx)
        if not self._is_admin(user):
            raise ApiError("FORBIDDEN", "只有管理员（第一个注册的账号）可以修改 AI 设置")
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
