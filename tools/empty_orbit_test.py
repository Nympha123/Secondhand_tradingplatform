"""空状态轨道动画测试：都有循环设置，显示时运行、隐藏时停止。"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.pop("CAMPUS_REDUCE_MOTION", None)  # 本测试要检查动画确实在运行
ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / ".libs"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from PyQt6.QtCore import QAbstractAnimation  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from client.ui.visual import (FavoriteOrbit, MyProductsOrbit, MessagesOrbit,  # noqa: E402
                               SearchOrbit)

PASSED = []
FAILED = []


def check(name, cond, detail=""):
    (PASSED if cond else FAILED).append(name)
    print("  [PASS]" if cond else "  [FAIL]", name, detail)


def main():
    app = QApplication(sys.argv)
    for cls in (FavoriteOrbit, MyProductsOrbit, MessagesOrbit, SearchOrbit):
        w = cls()
        w.show()
        app.processEvents()
        check(f"{cls.__name__} 无限循环", w.motion.loopCount() == -1, w.motion.loopCount())
        check(f"{cls.__name__} 显示时运行",
              w.motion.state() == QAbstractAnimation.State.Running)
        before = w.motion.currentValue()
        w.motion.setCurrentTime(700)
        check(f"{cls.__name__} 光点随动画移动", w.motion.currentValue() != before)
        w.hide()
        app.processEvents()
        check(f"{cls.__name__} 隐藏时停止",
              w.motion.state() == QAbstractAnimation.State.Stopped)
        w.deleteLater()
    print(f"\n结果：{len(PASSED)} 通过 / {len(FAILED)} 失败")
    if FAILED:
        print("失败项：" + "，".join(FAILED))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
