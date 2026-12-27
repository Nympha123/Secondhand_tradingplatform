"""下载 PyInstaller 依赖到 .build-libs（本机 pip 受限时用），然后可用 PyInstaller 打包。

用法： python tools/build_exe.py    之后：
    set PYTHONPATH=%CD%\\.build-libs
    python -m PyInstaller --noconfirm --clean --windowed --name CampusTrade --paths .libs --paths . client/app.py
    python -m PyInstaller --noconfirm --clean --console  --name CampusTradeServer --paths . server/main.py
"""
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIBS = ROOT / ".build-libs"
PKGS = ["pyinstaller", "pyinstaller-hooks-contrib", "altgraph", "pefile", "packaging",
        "pywin32-ctypes", "setuptools"]
PY = f"cp{sys.version_info.major}{sys.version_info.minor}"


def pick(urls):
    wheels = [u for u in urls if u["filename"].endswith(".whl")]
    for tag in ("py3-none-any", PY, "cp312", "abi3", "none-any"):
        for u in wheels:
            if tag in u["filename"] and ("win" in u["filename"] or "none-any" in u["filename"]):
                return u
    for u in wheels:
        if "none-any" in u["filename"]:
            return u
    return None


def main():
    LIBS.mkdir(exist_ok=True)
    for pkg in PKGS:
        try:
            meta = json.load(urllib.request.urlopen(f"https://pypi.org/pypi/{pkg}/json", timeout=60))
            wheel = pick(meta["urls"])
            if not wheel:
                print(f"[skip] {pkg}: no wheel")
                continue
            target = LIBS / wheel["filename"]
            if not target.exists():
                print(f"[get ] {pkg} <- {wheel['filename']}")
                with urllib.request.urlopen(wheel["url"], timeout=300) as resp:
                    target.write_bytes(resp.read())
            with zipfile.ZipFile(target) as zf:
                zf.extractall(LIBS)
        except Exception as exc:  # noqa: BLE001
            print(f"[fail] {pkg}: {exc}")
    print("done ->", LIBS)


if __name__ == "__main__":
    main()
