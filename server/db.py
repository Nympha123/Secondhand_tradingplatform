"""SQLite 数据访问层：建表、线程内连接、密码哈希。"""
import hashlib
import secrets
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_salt TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    nickname      TEXT NOT NULL,
    avatar        TEXT NOT NULL DEFAULT '',
    coins         INTEGER NOT NULL DEFAULT 1000,
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    seller_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    price       REAL NOT NULL CHECK (price >= 0),
    category    TEXT NOT NULL,
    condition   TEXT NOT NULL DEFAULT '九成新',
    tags        TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'on_sale',
    views       INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS favorites (
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    PRIMARY KEY (user_id, product_id)
);

CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    from_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    to_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content    TEXT NOT NULL,
    sentiment  TEXT NOT NULL DEFAULT '',
    is_read    INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS sessions (
    token      TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS product_images (
    product_id INTEGER PRIMARY KEY REFERENCES products(id) ON DELETE CASCADE,
    mime       TEXT NOT NULL DEFAULT 'image/jpeg',
    data       TEXT NOT NULL,
    thumb      TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS settings (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS transactions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id     INTEGER,
    seller_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    buyer_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title          TEXT NOT NULL,
    price          REAL NOT NULL,
    thumb          TEXT NOT NULL DEFAULT '',
    buyer_rating   INTEGER,
    seller_rating  INTEGER,
    created_at     TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);
CREATE INDEX IF NOT EXISTS idx_products_created ON products(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_messages_product ON messages(product_id, id);
CREATE INDEX IF NOT EXISTS idx_transactions_buyer ON transactions(buyer_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_transactions_seller ON transactions(seller_id, id DESC);
"""


def hash_password(password: str, salt: str = "") -> tuple:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return salt, digest.hex()


def verify_password(password: str, salt: str, expected: str) -> bool:
    _, actual = hash_password(password, salt)
    return secrets.compare_digest(actual, expected)


class Database:
    """每个线程持有自己的连接；WAL 模式下并发读写足够课设使用。"""

    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self.fts_enabled = False
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            self._migrate(conn)
            self._init_fts(conn)

    @staticmethod
    def _migrate(conn):
        """老库升级：补上后加的列（新库由 SCHEMA 直接建好）。"""
        def has_column(table, column):
            return any(row[1] == column for row in conn.execute(f"PRAGMA table_info({table})"))

        if not has_column("messages", "is_read"):
            conn.execute("ALTER TABLE messages ADD COLUMN is_read INTEGER NOT NULL DEFAULT 0")
        if not has_column("sessions", "expires_at"):
            conn.execute("ALTER TABLE sessions ADD COLUMN expires_at TEXT")
        if not has_column("users", "avatar"):
            conn.execute("ALTER TABLE users ADD COLUMN avatar TEXT NOT NULL DEFAULT ''")
        if not has_column("users", "coins"):
            # 虚拟交易代币：老账号与所有新账号统一初始 1000 硬币
            conn.execute("ALTER TABLE users ADD COLUMN coins INTEGER NOT NULL DEFAULT 1000")
        # 老库迁移：用户名统一成系统分配的数字 ID（从 100001 起，按原 id 顺序）
        rows = conn.execute("SELECT id, username FROM users ORDER BY id").fetchall()
        numeric = {str(r[1]) for r in rows if str(r[1]).isdigit()}
        candidate = max([100000] + [int(v) for v in numeric]) + 1
        for r in rows:
            if str(r[1]).isdigit():
                continue
            while str(candidate) in numeric:
                candidate += 1
            conn.execute("UPDATE users SET username = ? WHERE id = ?", (str(candidate), r[0]))
            numeric.add(str(candidate))
            candidate += 1
        conn.commit()

    def _init_fts(self, conn):
        """尽量启用 FTS5 三元组索引（中文子串检索）；不可用时自动退回 LIKE。"""
        try:
            conn.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS products_fts USING fts5("
                "title, description, tags, category, tokenize='trigram')")
            conn.execute(
                "CREATE TRIGGER IF NOT EXISTS products_fts_ai AFTER INSERT ON products BEGIN "
                "INSERT INTO products_fts(rowid, title, description, tags, category) "
                "VALUES (new.id, new.title, new.description, new.tags, new.category); END")
            conn.execute(
                "CREATE TRIGGER IF NOT EXISTS products_fts_ad AFTER DELETE ON products BEGIN "
                "DELETE FROM products_fts WHERE rowid = old.id; END")
            conn.execute(
                "CREATE TRIGGER IF NOT EXISTS products_fts_au AFTER UPDATE OF title, description, "
                "tags, category ON products BEGIN "
                "DELETE FROM products_fts WHERE rowid = old.id; "
                "INSERT INTO products_fts(rowid, title, description, tags, category) "
                "VALUES (new.id, new.title, new.description, new.tags, new.category); END")
            # 首次启用或索引缺失时重建一次
            n_src = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
            n_fts = conn.execute("SELECT COUNT(*) FROM products_fts").fetchone()[0]
            if n_src != n_fts:
                conn.execute("DELETE FROM products_fts")
                conn.execute(
                    "INSERT INTO products_fts(rowid, title, description, tags, category) "
                    "SELECT id, title, description, tags, category FROM products")
            conn.commit()
            self.fts_enabled = True
        except sqlite3.Error:
            self.fts_enabled = False

    def connect(self):
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(self.path, timeout=10.0, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA busy_timeout=5000")
            self._local.conn = conn
        return _Ctx(conn)

    def query(self, sql: str, params=()) -> list:
        with self.connect() as conn:
            return [dict(row) for row in conn.execute(sql, params).fetchall()]

    def query_one(self, sql: str, params=()):
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def execute(self, sql: str, params=()) -> int:
        with self.connect() as conn:
            cur = conn.execute(sql, params)
            conn.commit()
            return cur.lastrowid

    @contextmanager
    def transaction(self):
        with self.connect() as conn:
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise


class _Ctx:
    """让 `with db.connect() as conn` 复用线程连接而不关闭它。"""

    def __init__(self, conn):
        self._conn = conn

    def __enter__(self):
        return self._conn

    def __exit__(self, exc_type, exc, tb):
        if exc_type:
            self._conn.rollback()
        else:
            self._conn.commit()
        return False
