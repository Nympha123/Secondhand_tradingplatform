"""客户端版本与更新清单地址（桌面 EXE / Android APK / Web 共用同一份版本号）。"""
APP_VERSION = "1.4.40"
APP_VERSION_CODE = 44

# 云端静态更新清单：由 tools/make_release.py 生成，随 mobile/ 一起发布
UPDATE_MANIFEST_URL = (
    "https://campus-trade-374059-10-1497056853.sh.run.tcloudbase.com/releases/latest.json"
)


def version_tuple(value: str) -> tuple:
    parts = []
    for piece in str(value).strip().lstrip("vV").split("."):
        try:
            parts.append(int(piece))
        except ValueError:
            parts.append(0)
    return tuple(parts)


def is_newer(latest: str, current: str = APP_VERSION) -> bool:
    """latest 是否比 current 新（1.3.0 > 1.2.9 等）。"""
    a, b = version_tuple(latest), version_tuple(current)
    n = max(len(a), len(b))
    a += (0,) * (n - len(a))
    b += (0,) * (n - len(b))
    return a > b
