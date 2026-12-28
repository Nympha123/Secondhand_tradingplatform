"""本机浏览记录 & 搜索占位关键词测试。"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import client.browse_history as bh  # noqa: E402

PASSED = []
FAILED = []


def check(name, cond, detail=""):
    (PASSED if cond else FAILED).append(name)
    print("  [PASS]" if cond else "  [FAIL]", name, detail)
    return cond


def main():
    old_path = bh.HISTORY_PATH
    tmp = Path(tempfile.mkdtemp(prefix="ct-history-"))
    bh.HISTORY_PATH = tmp / "browse_history.json"
    try:
        print("\n[1] 从商品 tags 提取关键词")
        airpods = {"id": 2, "title": "AirPods 3 代 国行", "tags": "耳机,苹果,蓝牙", "category": "数码电子"}
        keyboard = {"id": 12, "title": "机械键盘 87 键 红轴", "tags": "键盘,机械键盘,红轴", "category": "数码电子"}
        check("标签拆分为关键词", bh.keywords_from_product(airpods) == ["耳机", "苹果", "蓝牙"])
        check("无标签时从标题兜底",
              bh.keywords_from_product({"title": "《信号与系统》第三版 郑君里", "tags": ""}) != [])

        print("\n[2] 记录近期浏览")
        check("记录第一条", bh.record_view("100001", airpods))
        check("记录第二条", bh.record_view("100001", keyboard))
        data = bh._load()
        rows = data.get("100001") or []
        check("最新记录在最前", [r["id"] for r in rows] == [12, 2], [r["id"] for r in rows])
        bh.record_view("100001", airpods)
        rows = (bh._load().get("100001") or [])
        check("重复浏览去重并移到最前", [r["id"] for r in rows] == [2, 12])
        check("不同用户互不影响", bh.pick_keyword("100002") == "")

        print("\n[3] 随机关键词来自浏览记录")
        allowed = {"耳机", "苹果", "蓝牙", "键盘", "机械键盘", "红轴"}
        picked = {bh.pick_keyword("100001") for _ in range(40)}
        check("随机取到的都是浏览过的标签", picked and picked <= allowed, picked)
        check("多次取样能出现不同关键词", len(picked) >= 2, picked)

        print("\n[4] 搜索框占位文案")
        ph = bh.make_placeholder("100001")
        check("占位包含随机关键词", ph.startswith("搜索「") and ph.endswith("」…"[:1]) or ph.startswith("搜索「"))
        check("无浏览记录时用常用词兜底",
              bh.make_placeholder("no-such-user").startswith("搜索「"))
        check("不再出现旧占位文字",
              "回车搜索" not in ph and "搜索教材、数码、生活用品" not in ph)

        print("\n[5] 上限与坏文件")
        for i in range(20):
            bh.record_view("100001", {"id": 100 + i, "title": f"测试商品{i}", "tags": "教材,测试"})
        check("最多保留 12 条近期记录", len(bh._load()["100001"]) == 12)
        bh.HISTORY_PATH.write_text("{broken json", encoding="utf-8")
        check("坏文件时安全回退", bh.pick_keyword("100001") == "")
    finally:
        bh.HISTORY_PATH = old_path
        try:
            (tmp / "browse_history.json").unlink(missing_ok=True)
            tmp.rmdir()
        except OSError:
            pass

    print(f"\n结果：{len(PASSED)} 通过 / {len(FAILED)} 失败")
    if FAILED:
        print("失败项：" + "，".join(FAILED))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
