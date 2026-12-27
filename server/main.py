"""服务器入口：python -m server.main [--host 0.0.0.0] [--port 8888] [--http-port 8080]

TCP 端口给桌面客户端用；HTTP 端口给手机 H5 / APK 用（同时提供网页静态文件）。
"""
import argparse
import os
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import DB_PATH, ROOT, load_config  # noqa: E402
from server.ai import AIClient  # noqa: E402
from server.db import Database  # noqa: E402
from server.http_api import HttpApi  # noqa: E402
from server.net import TradeServer  # noqa: E402
from server.seed import ensure_demo_images, seed_if_empty  # noqa: E402
from server.service import Service  # noqa: E402
from server.settings import SettingsStore  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="校园二手交易平台服务器")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--db", default=str(DB_PATH))
    parser.add_argument("--http-port", type=int, default=8765)
    parser.add_argument("--http-host", default="0.0.0.0")
    parser.add_argument("--no-tcp", action="store_true", help="只启动 HTTP API（云托管 / 容器部署用）")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    cfg = load_config()
    host = args.host or cfg["server"]["host"]
    port = args.port or int(cfg["server"]["port"])

    db = Database(args.db)
    store = SettingsStore(db, cfg.get("ai") or {})
    ai_cfg = dict(store.get_ai())
    # 云端可通过环境变量（如 CloudBase 云托管的环境变量）注入 AI Key，无需写入仓库
    if os.environ.get("DEEPSEEK_API_KEY", "").strip():
        ai_cfg.update(enabled=True, api_key=os.environ["DEEPSEEK_API_KEY"].strip())
        if os.environ.get("DEEPSEEK_BASE_URL"):
            ai_cfg["base_url"] = os.environ["DEEPSEEK_BASE_URL"]
        if os.environ.get("DEEPSEEK_MODEL"):
            ai_cfg["model"] = os.environ["DEEPSEEK_MODEL"]
    ai = AIClient({"ai": ai_cfg})
    if seed_if_empty(db, ai):
        print("初始化演示数据：3 个账号 / 12 件商品（密码均为 123456）")
    try:
        added_images = ensure_demo_images(db)
        if added_images:
            print(f"已给 {added_images} 件演示商品补上实物图")
    except Exception as exc:  # 图片缺失不应阻止服务器启动
        print(f"演示图片补充失败（忽略）：{exc}")

    service = Service(db, ai, store)

    # 手机 / 浏览器用的 HTTP API + 静态页面（0.0.0.0 便于同一 Wi-Fi 下的手机访问）
    mobile_dir = ROOT / "mobile"
    http_api = None
    if args.http_port and mobile_dir.is_dir():
        try:
            http_api = HttpApi(service, port=args.http_port, host=args.http_host, static_dir=mobile_dir)
            print(f"手机网页 / HTTP API: http://{host}:{args.http_port}  （局域网用本机 IP 访问）")
        except OSError as exc:
            print(f"HTTP 端口 {args.http_port} 未启动：{exc}")

    if args.no_tcp:
        if http_api is None:
            raise SystemExit("HTTP API 未启动，无法以 --no-tcp 模式运行")
        print("HTTP-only 模式（云托管）：只启动网页 + HTTP API")
        http_api.serve_forever()
        return

    if http_api is not None:
        threading.Thread(target=http_api.serve_forever, daemon=True).start()
    server = TradeServer(host, port, service, verbose=not args.quiet)
    server.serve_forever()


if __name__ == "__main__":
    main()
