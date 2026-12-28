"""全局配置：路径、服务器默认地址、AI 接口参数。"""
import json
import socket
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


def current_lan_ip() -> str:
    """取当前默认出口网卡的局域网 IPv4；WLAN 在热点间切换时能自动跟上。"""
    for target in (("223.5.5.5", 53), ("8.8.8.8", 80)):
        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(0.2)
            sock.connect(target)  # UDP connect 只选路由，不发送数据
            ip = sock.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
        except OSError:
            pass
        finally:
            if sock is not None:
                sock.close()
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass
    return FIXED_SERVER_HOST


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
    """登录页连接的服务器：config.json 的 client.host 优先，否则用当前实际局域网 IP。"""
    cfg = cfg if isinstance(cfg, dict) else load_config()
    extra = cfg.get("client") or {}
    fallback = current_lan_ip() or FIXED_SERVER_HOST
    host = str(extra.get("host") or fallback).strip() or fallback
    try:
        port = int(extra.get("port") or FIXED_SERVER_PORT)
    except (TypeError, ValueError):
        port = FIXED_SERVER_PORT
    return host, port


def save_config(cfg: dict) -> None:
    CONFIG_PATH.write_text(
        json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8"
    )
