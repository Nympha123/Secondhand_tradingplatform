"""客户端网络层：一条 TCP 长连接 + 同步请求/应答，线程安全。"""
import socket
import threading

from common.protocol import (ApiError, IdGenerator, ProtocolError, make_request,
                             recv_msg, send_msg)

DEFAULT_TIMEOUT = 15.0


class ServerUnavailable(Exception):
    """连不上服务器或连接中断。"""


class Client:
    def __init__(self, host="127.0.0.1", port=8888, timeout=DEFAULT_TIMEOUT):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.token = None
        self.user = None
        self._sock = None
        self._lock = threading.RLock()
        self._ids = IdGenerator()

    # ------------------------------------------------------------------ 连接
    def connect(self):
        with self._lock:
            self.close()
            try:
                sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
                sock.settimeout(self.timeout)
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except OSError as exc:
                raise ServerUnavailable(
                    f"无法连接服务器 {self.host}:{self.port}（{exc.strerror or exc}）") from exc
            self._sock = sock

    def close(self):
        with self._lock:
            if self._sock is not None:
                try:
                    self._sock.close()
                except OSError:
                    pass
                self._sock = None

    @property
    def connected(self) -> bool:
        return self._sock is not None

    # ------------------------------------------------------------------ 调用
    def call(self, action: str, **params) -> dict:
        with self._lock:
            if self._sock is None:
                raise ServerUnavailable("尚未连接服务器")
            req = make_request(action, params, token=self.token, req_id=self._ids.next())
            try:
                send_msg(self._sock, req)
                resp = recv_msg(self._sock)
            except (OSError, ProtocolError) as exc:
                self.close()
                raise ServerUnavailable(f"与服务器的连接中断：{exc}") from exc
            if resp is None:
                self.close()
                raise ServerUnavailable("服务器主动关闭了连接")
            if resp.get("id") != req["id"]:
                self.close()
                raise ServerUnavailable("应答序号不匹配，连接已重置")
            if not resp.get("ok"):
                err = resp.get("error") or {}
                raise ApiError(str(err.get("code", "UNKNOWN")),
                               str(err.get("message", "未知错误")))
            return resp.get("data") or {}
