"""客户端与服务器共用的通信协议。

帧格式： 4 字节大端长度 + UTF-8 JSON 正文
请求：   {"id": 1, "action": "auth.login", "token": "...", "data": {...}}
应答：   {"id": 1, "ok": true,  "data": {...}}
         {"id": 1, "ok": false, "error": {"code": "AUTH_FAILED", "message": "..."}}
"""
import json
import struct
import threading

MAX_FRAME = 16 * 1024 * 1024
HEADER = struct.Struct("!I")


class ProtocolError(Exception):
    """帧结构错误、超大报文或非法 JSON。"""


class ApiError(Exception):
    """业务错误：服务器返回的 ok=false。"""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def encode_frame(obj: dict) -> bytes:
    body = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(body) > MAX_FRAME:
        raise ProtocolError("报文超过大小上限")
    return HEADER.pack(len(body)) + body


def send_msg(sock, obj: dict) -> None:
    sock.sendall(encode_frame(obj))


def _recv_exact(sock, size: int):
    buf = bytearray()
    while len(buf) < size:
        chunk = sock.recv(size - len(buf))
        if not chunk:
            return None
        buf.extend(chunk)
    return bytes(buf)


def recv_msg(sock):
    head = _recv_exact(sock, HEADER.size)
    if head is None:
        return None
    (length,) = HEADER.unpack(head)
    if length > MAX_FRAME:
        raise ProtocolError("对端报文长度非法")
    body = _recv_exact(sock, length)
    if body is None:
        return None
    try:
        msg = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError("报文不是合法 JSON") from exc
    if not isinstance(msg, dict):
        raise ProtocolError("报文顶层必须是对象")
    return msg


def make_request(action: str, data=None, token=None, req_id: int = 0) -> dict:
    return {"id": req_id, "action": action, "token": token, "data": data or {}}


def make_ok(req_id: int, data=None) -> dict:
    return {"id": req_id, "ok": True, "data": data or {}}


def make_err(req_id: int, code: str, message: str) -> dict:
    return {"id": req_id, "ok": False, "error": {"code": code, "message": message}}


class IdGenerator:
    def __init__(self):
        self._lock = threading.Lock()
        self._value = 0

    def next(self) -> int:
        with self._lock:
            self._value += 1
            return self._value
