"""全局配置：路径、服务器默认地址、AI 接口参数。"""
import json
import sys
from pathlib import Path

if getattr(sys, "frozen", False):  # PyInstaller 打包后：data/config 放在 exe 同级目录
    ROOT = Path(sys.executable).resolve().parent
else:
    ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

DB_PATH = DATA_DIR / "trade.db"
CONFIG_PATH = ROOT / "config.json"

# 桌面登录页服务器 IP 输入框的默认值（当前本机局域网测试地址，可在登录页修改）
FIXED_SERVER_HOST = "192.168.151.183"
FIXED_SERVER_PORT = 8888

DEFAULT_CONFIG = {
    "server": {"host": "127.0.0.1", "port": 8888},
    # 可选：双机/局域网测试时在 exe 同级 config.json 写 client.host（本机局域网 IP）
    "client": {"host": "", "port": 8888},
    "ai": {
        "enabled": True,
        "base_url": "https://api.deepseek.com/v1",
        "api_key": "",
        "model": "deepseek-chat",
        "timeout": 40,
    },
}


def load_config() -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if CONFIG_PATH.exists():
        try:
            user = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return cfg
        for section, values in user.items():
            if isinstance(values, dict) and isinstance(cfg.get(section), dict):
                cfg[section].update(values)
            else:
                cfg[section] = values
    return cfg


def client_server(cfg: dict = None) -> tuple:
    """登录页连接的服务器：默认固定 127.0.0.1，也允许 config.json 的 client.host 覆盖做局域网测试。"""
    cfg = cfg if isinstance(cfg, dict) else load_config()
    extra = cfg.get("client") or {}
    host = str(extra.get("host") or FIXED_SERVER_HOST).strip() or FIXED_SERVER_HOST
    try:
        port = int(extra.get("port") or FIXED_SERVER_PORT)
    except (TypeError, ValueError):
        port = FIXED_SERVER_PORT
    return host, port


def save_config(cfg: dict) -> None:
    CONFIG_PATH.write_text(
        json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8"
    )
