"""生成 V1.3 发布物与更新清单：把 dist 下的 APK / EXE 复制到 mobile/releases/ 并写 latest.json。

用法： python tools/make_release.py
前提：已构建
  dist/CampusTradeMobile-<version>.apk
  dist/CampusTrade-<version>-Windows.exe
"""
import hashlib
import json
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from version import APP_VERSION, APP_VERSION_CODE  # noqa: E402

BASE = "https://campus-trade-374059-10-1497056853.sh.run.tcloudbase.com"
RELEASES = ROOT / "mobile" / "releases"
NOTES = [
    "首页：排序下拉和筛选按钮合并为一个深色方形三横线图标入口（48×38，悬停变深），点击打开「排序与筛选」弹层",
    "弹层新增排序选择（最新发布/价格低到高/价格高到低/浏览最多），与分类、成色、价格一起点击应用才生效；直接关闭不修改排序或筛选",
    "保留登录页右下角对齐、商品卡片重排、个人中心信誉分、近期浏览随机搜索关键词、登录页版本+黄色竖线、启动自动更新一次、小易 icon 头像/动态追问/悬浮入口、首页排除本人、点线背景、数字 ID 等前序改动",
    "本次为本地版本 1.4.19（APK versionCode 23），网页端仍等最后统一同步",
]


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    REL = f"{APP_VERSION}"
    apk = ROOT / "dist" / f"CampusTradeMobile-{REL}.apk"
    exe = ROOT / "dist" / f"CampusTrade-{REL}-Windows.exe"
    missing = [str(p) for p in (apk, exe) if not p.is_file()]
    if missing:
        print("缺少构建产物：")
        for m in missing:
            print(" -", m)
        return 1
    RELEASES.mkdir(parents=True, exist_ok=True)
    for src in (apk, exe):
        shutil.copyfile(src, RELEASES / src.name)

    manifest = {
        "version": APP_VERSION,
        "version_code": APP_VERSION_CODE,
        "released_at": date.today().isoformat(),
        "notes": NOTES,
        "web_url": BASE + "/",
        "web": {"version": APP_VERSION, "url": BASE + "/"},
        "windows": {
            "version": APP_VERSION, "version_code": APP_VERSION_CODE,
            "file": exe.name, "size": exe.stat().st_size, "sha256": digest(exe),
            "url": f"{BASE}/releases/{exe.name}",
        },
        "android": {
            "version": APP_VERSION, "version_code": APP_VERSION_CODE,
            "file": apk.name, "size": apk.stat().st_size, "sha256": digest(apk),
            "url": f"{BASE}/releases/{apk.name}",
        },
        "local": {
            "available": True,
            "hint": "本地版保留：项目目录 dist/CampusTradeServer（服务端）+ dist/CampusTrade（桌面端）；"
                    "也可运行 python -m server.main 后访问 http://127.0.0.1:8765/ 使用本地网页版。",
        },
        "rollback": {
            "old_android": f"{BASE}/CampusTradeMobile.apk",
            "note": "旧版 v1.2 APK 仍可下载；本地目录中的旧构建与数据库备份（docs/backup/）不受云端更新影响。",
        },
    }
    out = RELEASES / "latest.json"
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", out)
    for k in ("windows", "android"):
        m = manifest[k]
        print(f"  {k}: {m['file']}  {m['size']/1048576:.2f} MB  sha256 {m['sha256'][:16]}…")
    return 0


if __name__ == "__main__":
    sys.exit(main())
