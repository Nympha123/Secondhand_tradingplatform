"""本机近期浏览记录：给首页搜索框生成一个来自最近浏览商品的随机关键词。

只保存生成占位提示所需的商品 id/标题/关键词标签/浏览时间，不保存图片或描述。
按数字 ID 分账号保存；游客使用 guest 键。数据保存在 data/browse_history.json。
"""
import json
import random
import re
from datetime import datetime

from config import DATA_DIR

HISTORY_PATH = DATA_DIR / "browse_history.json"
MAX_RECENT = 12
DEFAULT_KEYWORDS = ("耳机", "教材", "台灯", "机械键盘", "运动鞋", "羽毛球拍")


def _load():
    try:
        data = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError, ValueError):
        return {}


def _save(data):
    try:
        HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
        HISTORY_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass


def keywords_from_product(product):
    """从商品的 tags 取关键词；没有 tags 时再从标题/分类里兜底。"""
    if not isinstance(product, dict):
        return []
    raw_tags = product.get("tags") or ""
    if isinstance(raw_tags, (list, tuple)):
        parts = [str(x) for x in raw_tags]
    else:
        parts = re.split(r"[,，、;；|\s]+", str(raw_tags))
    out = []
    for part in parts:
        text = part.strip()
        if 2 <= len(text) <= 12 and text not in out and not text.isdigit():
            out.append(text)
    if not out:
        title = str(product.get("title") or "").strip()
        for part in re.split(r"[《》（）()【】\[\]·—/|,，、\s]+", title):
            text = part.strip()
            if 2 <= len(text) <= 12 and text not in out and not text.isdigit():
                out.append(text)
    if not out:
        category = str(product.get("category") or "").strip()
        if 2 <= len(category) <= 12:
            out.append(category)
    return out[:6]


def record_view(user_key, product):
    """记录一次商品详情浏览；同一商品再次浏览会移到最前。"""
    keywords = keywords_from_product(product)
    if not keywords:
        return False
    key = str(user_key or "guest")
    data = _load()
    rows = data.get(key)
    if not isinstance(rows, list):
        rows = []
    pid = product.get("id")
    rows = [r for r in rows if not (isinstance(r, dict) and r.get("id") == pid)]
    rows.insert(0, {
        "id": pid,
        "title": str(product.get("title") or "")[:80],
        "keywords": keywords,
        "viewed_at": datetime.now().isoformat(timespec="seconds"),
    })
    data[key] = rows[:MAX_RECENT]
    _save(data)
    return True


def pick_keyword(user_key):
    """从最近 8 条浏览记录的标签里随机取一个关键词；无记录返回空串。"""
    key = str(user_key or "guest")
    rows = _load().get(key)
    if not isinstance(rows, list):
        return ""
    pool = []
    for row in rows[:8]:
        if not isinstance(row, dict):
            continue
        for word in (row.get("keywords") or []):
            text = str(word).strip()
            if 2 <= len(text) <= 12 and text not in pool:
                pool.append(text)
    return random.choice(pool) if pool else ""


def make_placeholder(user_key):
    """搜索框占位文字：近期浏览过的关键词随机取一个；没有记录时用常用词兜底。"""
    keyword = pick_keyword(user_key) or random.choice(DEFAULT_KEYWORDS)
    return f"搜索「{keyword}」…"
