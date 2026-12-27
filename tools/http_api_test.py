"""移动端 HTTP API 测试：静态页、CORS、JSON 接口、登录与价格走势。"""
import json
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from server.ai import AIClient  # noqa: E402
from server.db import Database  # noqa: E402
from server.http_api import HttpApi  # noqa: E402
from server.seed import seed_if_empty  # noqa: E402
from server.service import Service  # noqa: E402
from server.settings import SettingsStore  # noqa: E402

passed, failed = [], []


def check(name, ok, detail=""):
    (passed if ok else failed).append(name)
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  {detail}" if not ok else ""))


def main():
    tmp = ROOT / ".test-tmp"
    tmp.mkdir(exist_ok=True)
    db_path = tmp / "http-api.db"
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(db_path) + suffix)
        if p.exists():
            p.unlink()
    db = Database(db_path)
    ai = AIClient({"ai": {"enabled": False, "api_key": ""}})
    store = SettingsStore(db, {"enabled": False, "api_key": ""})
    seed_if_empty(db, ai)
    http = HttpApi(Service(db, ai, store), port=0, host="127.0.0.1", static_dir=ROOT / "mobile")
    port = http.httpd.server_address[1]
    threading.Thread(target=http.serve_forever, daemon=True).start()
    time.sleep(0.3)
    base = f"http://127.0.0.1:{port}"

    def get(path):
        with urllib.request.urlopen(base + path, timeout=10) as r:
            return r.status, r.headers, r.read()

    def post(action, data=None, token=None):
        req = urllib.request.Request(base + "/api/" + action, data=json.dumps(
            {"token": token, "data": data or {}}).encode("utf-8"),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8"))

    try:
        status, headers, body = get("/")
        check("GET / 返回移动端 index.html", status == 200 and "校园易物" in body.decode("utf-8"))
        check("静态样式可访问", get("/style.css")[0] == 200)
        check("图标可访问", get("/icons/icon-192.png")[0] == 200)
        check("CORS 允许跨域", headers.get("Access-Control-Allow-Origin") == "*")
        check("GET /api/ping", json.loads(get("/api/ping")[2])["data"]["pong"] is True)
        res = post("product.list")
        check("POST /api/product.list 免登录可用", res["ok"] and res["data"]["total"] == 12)
        login = post("auth.login", {"username": "100001", "password": "123456"})
        check("HTTP 登录返回 token", login["ok"] and bool(login["data"]["token"]))
        token = login["data"]["token"]
        me = post("auth.me", token=token)
        check("HTTP 鉴权生效", me["ok"] and me["data"]["user"]["username"] == "100001")
        bad = post("product.set_status", {"product_id": 1, "status": "sold"})
        check("未登录写操作被拒绝", (not bad["ok"]) and bad["error"]["code"] == "AUTH_REQUIRED", str(bad)[:200])
        trend = post("ai.price_trend", {"title": "测试耳机", "category": "数码电子", "condition": "九成新"}, token)
        d = trend.get("data", {})
        check("HTTP 价格走势接口", trend["ok"] and len(d.get("points", [])) == 6 and d.get("new_price", 0) > 0)
        check("未知 action 返回错误 JSON", post("nope.nope")["ok"] is False)
    finally:
        http.shutdown()

    print(f"\n结果：{len(passed)} 通过 / {len(failed)} 失败")
    if failed:
        print("失败项：" + "，".join(failed))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
