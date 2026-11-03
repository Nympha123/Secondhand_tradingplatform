"""服务器入口：python -m server.main [--host 0.0.0.0] [--port 8888]"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import DB_PATH, load_config  # noqa: E402
from server.ai import AIClient  # noqa: E402
from server.db import Database  # noqa: E402
from server.net import TradeServer  # noqa: E402
from server.seed import seed_if_empty  # noqa: E402
from server.service import Service  # noqa: E402
from server.settings import SettingsStore  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="校园二手交易平台服务器")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--db", default=str(DB_PATH))
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    cfg = load_config()
    host = args.host or cfg["server"]["host"]
    port = args.port or int(cfg["server"]["port"])

    db = Database(args.db)
    store = SettingsStore(db, cfg.get("ai") or {})
    ai_cfg = store.get_ai()
    ai = AIClient({"ai": ai_cfg})
    if seed_if_empty(db, ai):
        print("初始化演示数据：3 个账号 / 12 件商品（密码均为 123456）")

    service = Service(db, ai, store)
    server = TradeServer(host, port, service, verbose=not args.quiet)
    server.serve_forever()


if __name__ == "__main__":
    main()
