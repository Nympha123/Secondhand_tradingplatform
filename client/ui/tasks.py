"""把阻塞的网络请求放到后台线程，避免卡住 UI。"""
from PyQt6.QtCore import QThread, pyqtSignal

from client.net import ServerUnavailable
from common.protocol import ApiError


class Task(QThread):
    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str, str)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self._fn = fn

    def run(self):
        try:
            result = self._fn()
        except ApiError as exc:
            self.failed.emit(exc.code, exc.message)
        except ServerUnavailable as exc:
            self.failed.emit("OFFLINE", str(exc))
        except Exception as exc:  # 兜底：任何异常都不能让客户端崩掉
            self.failed.emit("CLIENT_ERROR", f"{type(exc).__name__}: {exc}")
        else:
            self.succeeded.emit(result)


class TaskRunner:
    """挂在窗口上的任务收集器，保证 QThread 对象在运行期间不被回收。"""

    def __init__(self, owner):
        self.owner = owner
        self._tasks = []

    def run(self, fn, on_ok=None, on_err=None) -> Task:
        task = Task(fn, self.owner)
        if on_ok:
            task.succeeded.connect(on_ok)
        if on_err:
            task.failed.connect(on_err)
        task.finished.connect(lambda: self._finish(task))
        self._tasks.append(task)
        task.start()
        return task

    def _finish(self, task):
        if task in self._tasks:
            self._tasks.remove(task)
        task.deleteLater()

    def stop_all(self):
        for task in list(self._tasks):
            task.wait(200)
