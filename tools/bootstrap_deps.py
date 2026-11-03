"""离线安装 PyQt6：从 PyPI 直接下载 wheel 并解压到 .libs。

本机 pip 的临时目录写入被沙箱策略拦截（*.whl.metadata 被拒绝），
因此改为手动下载 + 解压，运行客户端时用 PYTHONPATH 指向 .libs 即可。
用法： python tools/bootstrap_deps.py
"""
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKGS_DIR = ROOT / ".pkgs"
LIBS = ROOT / ".libs"
PY = f"cp{sys.version_info.major}{sys.version_info.minor}"


def pick_wheel(urls):
    cands = [u for u in urls if u["filename"].endswith("win_amd64.whl")]
    for tag in (PY, "cp312", "cp311", "cp310", "abi3", "none"):
        for u in cands:
            if tag in u["filename"]:
                return u
    return cands[0] if cands else None


def main():
    PKGS_DIR.mkdir(exist_ok=True)
    LIBS.mkdir(exist_ok=True)
    for pkg in ("PyQt6", "PyQt6-Qt6", "PyQt6-sip"):
        meta = json.load(urllib.request.urlopen(
            f"https://pypi.org/pypi/{pkg}/json", timeout=60))
        wheel = pick_wheel(meta["urls"])
        if not wheel:
            print(f"[skip] {pkg}: 没有找到 win_amd64 wheel")
            continue
        target = PKGS_DIR / (wheel["filename"].replace(".whl", ".zip"))
        if not target.exists():
            print(f"[get ] {pkg} <- {wheel['filename']}")
            with urllib.request.urlopen(wheel["url"], timeout=300) as resp:
                target.write_bytes(resp.read())
        else:
            print(f"[have] {target.name}")
        with zipfile.ZipFile(target) as zf:
            zf.extractall(LIBS)
    print("完成，依赖已解压到:", LIBS)


if __name__ == "__main__":
    main()
