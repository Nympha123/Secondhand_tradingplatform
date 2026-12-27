"""并发测试：50 个客户端同时登录并读商品列表，统计成功率和延迟。

用法： python tools/concurrency_test.py [线程数] [每线程请求数]
结果会打印并把摘要写入 docs/并发测试结果.md。
"""
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from client.net import Client  # noqa: E402
from server.ai import AIClient  # noqa: E402
from server.db import Database  # noqa: E402
from server.net import TradeServer  # noqa: E402
from server.seed import seed_if_empty  # noqa: E402
from server.service import Service  # noqa: E402
from server.settings import SettingsStore  # noqa: E402

PORT = 18903
N_THREADS = int(sys.argv[1]) if len(sys.argv) > 1 else 50
N_REQUESTS = int(sys.argv[2]) if len(sys.argv) > 2 else 10


def main():
    tmp = ROOT / ".test-tmp"
    tmp.mkdir(exist_ok=True)
    db_path = tmp / "concurrency.db"
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(db_path) + suffix)
        if p.exists():
            p.unlink()
    db = Database(db_path)
    ai = AIClient({"ai": {"enabled": False, "api_key": ""}})
    store = SettingsStore(db, {"enabled": False, "api_key": ""})
    seed_if_empty(db, ai)
    server = TradeServer("127.0.0.1", PORT, Service(db, ai, store), verbose=False)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    time.sleep(0.5)

    latencies = []
    errors = []
    lock = threading.Lock()
    barrier = threading.Barrier(N_THREADS)

    def worker(index):
        lat = []
        try:
            c = Client("127.0.0.1", PORT, timeout=30)
            c.connect()
            c.token = c.call("auth.login", username="100001", password="123456")["token"]
            barrier.wait(timeout=60)
            for k in range(N_REQUESTS):
                t0 = time.perf_counter()
                c.call("product.list", page=1 + k % 2, sort="new")
                lat.append((time.perf_counter() - t0) * 1000)
            c.close()
        except Exception as exc:  # noqa: BLE001
            with lock:
                errors.append(f"worker{index}: {type(exc).__name__}: {exc}")
        with lock:
            latencies.extend(lat)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(N_THREADS)]
    started = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=120)
    elapsed = time.perf_counter() - started
    server.shutdown()

    lat_sorted = sorted(latencies)
    total_req = N_THREADS * N_REQUESTS

    def pct(p):
        if not lat_sorted:
            return 0.0
        k = min(len(lat_sorted) - 1, int(len(lat_sorted) * p / 100))
        return lat_sorted[k]

    print(f"线程数 {N_THREADS}  每线程请求 {N_REQUESTS}")
    print(f"总请求 {len(latencies)}/{total_req}  成功 {total_req - len(errors)}  失败 {len(errors)}")
    print(f"总耗时 {elapsed:.2f}s  QPS {len(latencies) / elapsed:.1f}")
    print(f"平均延迟 {sum(lat_sorted) / max(1, len(lat_sorted)):.2f} ms  "
          f"P95 {pct(95):.2f} ms  最大 {max(lat_sorted or [0]):.2f} ms")
    for e in errors[:5]:
        print("  ", e)
    if lat_sorted:
        summary = [
            "# 并发测试结果",
            "",
            f"- 日期：{time.strftime('%Y-%m-%d')}",
            f"- 服务端：单进程，每连接一个线程；SQLite WAL",
            f"- 并发连接：{N_THREADS}，每线程 {N_REQUESTS} 次 product.list",
            f"- 成功 / 总数：{total_req - len(errors)} / {total_req}",
            f"- 总耗时：{elapsed:.2f} s，QPS ≈ {len(latencies) / elapsed:.1f}",
            f"- 平均延迟：{sum(lat_sorted) / len(lat_sorted):.2f} ms，P95：{pct(95):.2f} ms，"
            f"最大：{max(lat_sorted):.2f} ms",
            f"- 失败数：{len(errors)}",
            "",
        ]
        (ROOT / "docs" / "并发测试结果.md").write_text("\n".join(summary), encoding="utf-8")
        print("已写入 docs/并发测试结果.md")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
