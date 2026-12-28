"""无 Gradle 直接打包 Android WebView APK（使用 local .android-sdk 里的 build-tools）。

用法： python android/build_apk.py
产物： dist/CampusTradeMobile.apk
"""
import argparse
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AND = ROOT / "android"
SDK = ROOT / ".android-sdk"
BT = SDK / "build-tools" / "34.0.0"
JAR = SDK / "platforms" / "android-34" / "android.jar"
OUT = AND / "out"
DIST = ROOT / "dist"


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd)[:180])
    r = subprocess.run(cmd, **kw)
    if r.returncode != 0:
        raise SystemExit(f"command failed ({r.returncode})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--launch-url", default="",
                        help="仅局域网测试包：APK 启动时访问的地址，例如 http://192.168.1.5:8765/")
    parser.add_argument("--api-base", default="",
                        help="仅局域网测试包：直接写入内置 H5 的默认服务器地址，例如 http://192.168.1.5:8765")
    args = parser.parse_args()
    for path in (BT, JAR):
        if not path.exists():
            raise SystemExit(f"missing Android SDK part: {path}")
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "gen").mkdir(parents=True)
    (OUT / "classes").mkdir()
    (OUT / "dex").mkdir()

    # 1) 拷贝 H5 资源 + 图标
    assets_www = AND / "assets" / "www"
    if assets_www.exists():
        shutil.rmtree(assets_www)
    # 安装包/下载目录不进 APK 内置资源，避免 APK 自我嵌套、体积膨胀
    shutil.copytree(ROOT / "mobile", assets_www,
                    ignore=shutil.ignore_patterns("releases", "*.apk", "*.exe", "*.zip"))
    drawable = AND / "res" / "drawable"
    drawable.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "mobile" / "icons" / "icon-192.png", drawable / "ic_launcher.png")
    if args.api_base.strip():
        index_file = assets_www / "index.html"
        html = index_file.read_text(encoding="utf-8")
        marker = '<script src="app.js"></script>'
        if marker not in html:
            raise SystemExit("mobile/index.html 找不到 app.js 脚本标签")
        injected = ('<script>window.__CT_API_BASE__ = '
                    + json.dumps(args.api_base.strip()) + ';</script>\n' + marker)
        index_file.write_text(html.replace(marker, injected, 1), encoding="utf-8")
    launch_marker = AND / "assets" / "launch_url.txt"
    if args.launch_url.strip():
        launch_marker.write_text(args.launch_url.strip(), encoding="utf-8")
    elif args.api_base.strip():
        # 直接用内置 H5 登录页；即使服务器暂时连不上也能显示登录界面和服务器地址
        launch_marker.write_text("file:///android_asset/www/index.html", encoding="utf-8")
    elif launch_marker.exists():
        launch_marker.unlink()

    # 2) aapt2 编译资源并链接
    run([str(BT / "aapt2.exe"), "compile", "--dir", str(AND / "res"), "-o", str(OUT / "res.zip")])
    run([str(BT / "aapt2.exe"), "link", "-o", str(OUT / "base.apk"), "-I", str(JAR),
         "--manifest", str(AND / "AndroidManifest.xml"), "-R", str(OUT / "res.zip"),
         "-A", str(AND / "assets"), "--java", str(OUT / "gen"),
         "--min-sdk-version", "24", "--target-sdk-version", "34", "--auto-add-overlay"])

    # 3) javac -> d8
    sources = [str(AND / "src" / "com" / "campustrade" / "mobile" / "MainActivity.java")]
    rfile = OUT / "gen" / "com" / "campustrade" / "mobile" / "R.java"
    if rfile.exists():
        sources.append(str(rfile))
    run(["javac", "-encoding", "UTF-8", "-source", "8", "-target", "8", "-classpath", str(JAR),
         "-d", str(OUT / "classes")] + sources)
    classes = [str(p) for p in (OUT / "classes").rglob("*.class")]
    run(["cmd", "/c", str(BT / "d8.bat"), "--lib", str(JAR), "--min-api", "24",
         "--output", str(OUT / "dex")] + classes)
    dex = OUT / "dex" / "classes.dex"
    if not dex.exists():
        raise SystemExit("classes.dex not generated")

    # 4) 把 classes.dex 加进 apk（不压缩，方便对齐）
    unsigned = OUT / "unsigned.apk"
    shutil.copyfile(OUT / "base.apk", unsigned)
    with zipfile.ZipFile(unsigned, "a", zipfile.ZIP_STORED) as zf:
        zf.write(dex, "classes.dex")

    # 5) 对齐 + 签名
    aligned = OUT / "aligned.apk"
    run([str(BT / "zipalign.exe"), "-f", "4", str(unsigned), str(aligned)])
    ks = AND / "debug.keystore"
    if not ks.exists():
        run(["keytool", "-genkeypair", "-keystore", str(ks), "-storepass", "android",
             "-keypass", "android", "-alias", "campustrade", "-keyalg", "RSA", "-keysize", "2048",
             "-validity", "10000", "-dname", "CN=CampusTrade, OU=Student, O=CampusTrade, C=CN"])
    DIST.mkdir(exist_ok=True)
    apk = DIST / "CampusTradeMobile.apk"
    if apk.exists():
        apk.unlink()
    run(["cmd", "/c", str(BT / "apksigner.bat"), "sign", "--ks", str(ks), "--ks-pass", "pass:android",
         "--key-pass", "pass:android", "--out", str(apk), str(aligned)])
    run(["cmd", "/c", str(BT / "apksigner.bat"), "verify", "--print-certs", str(apk)])
    if launch_marker.exists():
        launch_marker.unlink()
    print("APK OK:", apk, round(apk.stat().st_size / 1024), "KB")


if __name__ == "__main__":
    main()
