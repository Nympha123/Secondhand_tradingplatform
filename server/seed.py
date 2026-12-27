"""首次运行时写入演示账号与商品，让界面一打开就有内容。"""
import base64
from pathlib import Path

from server.db import hash_password

DEMO_PASSWORD = "123456"
SEED_IMAGES_DIR = Path(__file__).resolve().parent.parent / "seed_images"


def _load_seed_images(index: int):
    """读取 seed_images/NN.jpg 与 NN_thumb.jpg，返回 (完整图 base64, 缩略图 base64)。"""
    full = SEED_IMAGES_DIR / f"{index:02d}.jpg"
    thumb = SEED_IMAGES_DIR / f"{index:02d}_thumb.jpg"
    if not full.is_file() or not thumb.is_file():
        return None
    return (base64.b64encode(full.read_bytes()).decode("ascii"),
            base64.b64encode(thumb.read_bytes()).decode("ascii"))


def _attach_image(db, product_id: int, index: int) -> bool:
    pair = _load_seed_images(index)
    if not pair:
        return False
    db.execute("INSERT OR IGNORE INTO product_images(product_id, mime, data, thumb) "
               "VALUES(?,?,?,?)", (product_id, "image/jpeg", pair[0], pair[1]))
    return True


def ensure_demo_images(db) -> int:
    """给已有数据库里的演示商品补上实物图；已有图片（含用户上传）不覆盖。"""
    added = 0
    for i, (_, title, *_rest) in enumerate(DEMO_PRODUCTS):
        row = db.query_one("SELECT id FROM products WHERE title = ?", (title,))
        if not row:
            continue
        if db.query_one("SELECT 1 FROM product_images WHERE product_id = ?", (row["id"],)):
            continue
        if _attach_image(db, row["id"], i + 1):
            added += 1
    return added

DEMO_USERS = [
    ("100001", "林小满", 0),
    ("100002", "陈昊", 0),
    ("100003", "苏晴", 0),
]

DEMO_PRODUCTS = [
    ("100001", "《信号与系统》第三版 郑君里", "教材书籍", "九成新", 32,
     "上学期用的教材，书里重点章节有少量荧光笔标记，其余很干净。附赠自己整理的手写笔记复印件，"
     "考试周救急很实用。", "考研,教材,信号与系统"),
    ("100001", "AirPods 3 代 国行", "数码电子", "九成新", 520,
     "去年双十一买的，一直戴保护壳使用，电池健康良好，左右耳续航都在 4 小时以上。"
     "盒子、数据线、保修卡都在，可当场连接试听。", "耳机,苹果,蓝牙"),
    ("100002", "罗技 M720 无线鼠标", "数码电子", "八成新", 95,
     "办公用了一年，滚轮和侧键都正常，底部有轻微使用痕迹。支持三设备切换，"
     "送一节新电池，宿舍写代码很方便。", "鼠标,罗技,办公"),
    ("100002", "宿舍小冰箱 50L", "生活用品", "八成新", 260,
     "毕业清仓，制冷正常，噪音很小，门上有一道划痕不影响使用。自提，"
     "在韵苑 12 栋，需要两个人一起搬。", "冰箱,宿舍,毕业清仓"),
    ("100003", "宜家 MARKUS 人体工学椅", "生活用品", "九成新", 380,
     "坐了一年半，网面没有破损，气杆正常不漏气。因为要搬去外地所以出掉，"
     "自提优先，可小刀。", "椅子,人体工学,宜家"),
    ("100003", "尤克里里 23 寸 单板", "乐器文娱", "九成新", 180,
     "入门时买的，音准很好，配琴包、背带和变调夹。弹了半年就吃灰了，"
     "适合想学又不想花太多钱的同学。", "尤克里里,乐器,入门"),
    ("100001", "迪卡侬 羽毛球拍 双拍装", "运动器材", "八成新", 70,
     "打了一个学期，拍框没有磕碰，线还是原装线。送三个训练球和拍套，"
     "约球可以直接上手。", "羽毛球,运动,迪卡侬"),
    ("100002", "《数据结构（C 语言版）》严蔚敏", "教材书籍", "七成新", 18,
     "经典教材，书角有点卷，内页笔记较多但都是铅笔，可以擦掉。"
     "配套的习题册也一起送。", "教材,数据结构,计算机"),
    ("100003", "小米台灯 Pro", "生活用品", "九成新", 89,
     "无频闪，支持色温调节，用来看书和写代码都舒服。原装电源适配器在，"
     "宿舍熄灯后接充电宝也能用。", "台灯,小米,护眼"),
    ("100002", "Nike 运动鞋 42 码", "服饰鞋包", "八成新", 150,
     "买大了一码，只穿过几次，鞋底磨损很轻。已经清洗过，鞋盒还在，"
     "42 码偏正常码，建议脚长 26cm 左右。", "球鞋,Nike,42码"),
    ("100001", "机械键盘 87 键 红轴", "数码电子", "八成新", 160,
     "宿舍用了一年，键帽有轻微油光，轴体手感依旧，全键无冲。"
     "附增补键帽和拔键器，可现场试打。", "键盘,机械键盘,红轴"),
    ("100003", "考研英语一 真题套装", "教材书籍", "九成新", 45,
     "黄皮书全套，只做了前五年的题，后面都是空白。附赠自己整理的作文模板，"
     "适合 26 考研的同学。", "考研,英语,真题"),
]


def seed_if_empty(db, ai):
    if db.query_one("SELECT id FROM users LIMIT 1"):
        return False
    for username, nickname, _ in DEMO_USERS:
        salt, digest = hash_password(DEMO_PASSWORD)
        db.execute(
            "INSERT INTO users(username, password_salt, password_hash, nickname) VALUES(?,?,?,?)",
            (username, salt, digest, nickname))
    users = {row["username"]: row["id"] for row in db.query("SELECT id, username FROM users")}
    for i, (owner, title, category, condition, price, desc, tags) in enumerate(DEMO_PRODUCTS):
        pid = db.execute(
            "INSERT INTO products(seller_id, title, description, price, category, condition, tags, "
            "views, created_at) VALUES(?,?,?,?,?,?,?,?, datetime('now', 'localtime', ?))",
            (users[owner], title, desc, price, category, condition, tags,
             18 + i * 7, f"-{i * 5 + 1} hours"))
        _attach_image(db, pid, i + 1)
    return True
