"""运行期设置：AI 配置存在数据库里，改完立即生效，不需要重启服务器。

优先级：数据库 settings 表 > config.json > 内置默认值。
config.json 只作为首次启动的引导值，界面上改过之后就以数据库为准。
"""
import json

DEFAULT_AI = {
    "enabled": True,
    "base_url": "https://api.deepseek.com/v1",
    "api_key": "",
    "model": "deepseek-chat",
    "timeout": 40,
}

PRESETS = [
    {"id": "deepseek", "name": "DeepSeek", "base_url": "https://api.deepseek.com/v1",
     "model": "deepseek-chat"},
    {"id": "dashscope", "name": "通义千问", "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
     "model": "qwen-plus"},
    {"id": "moonshot", "name": "Kimi", "base_url": "https://api.moonshot.cn/v1",
     "model": "moonshot-v1-8k"},
    {"id": "openai", "name": "OpenAI", "base_url": "https://api.openai.com/v1",
     "model": "gpt-4o-mini"},
    {"id": "ollama", "name": "本地 Ollama", "base_url": "http://127.0.0.1:11434/v1",
     "model": "qwen2.5:7b"},
]


def mask_key(key: str) -> str:
    """只回显首尾各 4 位，避免把完整密钥发给客户端。"""
    key = (key or "").strip()
    if not key:
        return ""
    if len(key) <= 10:
        return key[:2] + "****"
    return f"{key[:5]}****{key[-4:]}"


class SettingsStore:
    def __init__(self, db, bootstrap_cfg: dict):
        self.db = db
        base = dict(DEFAULT_AI)
        base.update({k: v for k, v in (bootstrap_cfg or {}).items() if k in DEFAULT_AI})
        self.bootstrap = base

    def get_ai(self) -> dict:
        cfg = dict(self.bootstrap)
        row = self.db.query_one("SELECT value FROM settings WHERE key = 'ai'")
        if row:
            try:
                stored = json.loads(row["value"])
            except (TypeError, json.JSONDecodeError):
                stored = {}
            if isinstance(stored, dict):
                cfg.update({k: v for k, v in stored.items() if k in DEFAULT_AI})
        return cfg

    def save_ai(self, patch: dict) -> dict:
        cfg = self.get_ai()
        for key in ("enabled", "base_url", "api_key", "model", "timeout"):
            if key in patch:
                cfg[key] = patch[key]
        self.db.execute(
            "INSERT INTO settings(key, value, updated_at) VALUES('ai', ?, datetime('now', 'localtime')) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
            (json.dumps(cfg, ensure_ascii=False),))
        return cfg

    def updated_at(self) -> str:
        row = self.db.query_one("SELECT updated_at FROM settings WHERE key = 'ai'")
        return row["updated_at"] if row else ""

    def public_view(self) -> dict:
        cfg = self.get_ai()
        return {
            "enabled": bool(cfg["enabled"]),
            "base_url": cfg["base_url"],
            "model": cfg["model"],
            "timeout": cfg["timeout"],
            "has_key": bool(cfg["api_key"]),
            "key_hint": mask_key(cfg["api_key"]),
            "running": bool(cfg["enabled"] and cfg["api_key"] and cfg["base_url"]),
            "updated_at": self.updated_at(),
            "presets": PRESETS,
        }
