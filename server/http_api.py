"""HTTP API + 移动 Web 前端静态文件服务（给手机 H5 / APK 使用）。

接口与 TCP 协议一一对应：
    POST /api/<action>
    body: {"token": "...", "data": {...}}
    resp: {"ok": true, "data": {...}} 或 {"ok": false, "error": {"code","message"}}
GET / 返回 mobile/index.html，其余静态资源从 mobile/ 目录读取。
"""
import json
import mimetypes
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from common.protocol import ApiError

MAX_BODY = 12 * 1024 * 1024


def _make_handler(service, static_dir: Path):
    class Handler(BaseHTTPRequestHandler):
        server_version = "CampusTradeHTTP/1.1"

        def log_message(self, fmt, *args):  # 静默，避免刷屏
            pass

        def _send(self, code, body: bytes, ctype="application/json; charset=utf-8", extra=None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _json(self, code, obj):
            self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

        def do_OPTIONS(self):
            self._send(204, b"")

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            if path == "/api/ping":
                self._json(200, {"ok": True, "data": {"pong": True}})
                return
            rel = urllib.parse.unquote(path.lstrip("/")) or "index.html"
            target = (static_dir / rel).resolve()
            try:
                target.relative_to(static_dir.resolve())
            except ValueError:
                self._json(403, {"ok": False, "error": {"code": "FORBIDDEN", "message": "非法路径"}})
                return
            if not target.is_file():
                # SPA 回退
                target = static_dir / "index.html"
                if not target.is_file():
                    self._json(404, {"ok": False, "error": {"code": "NOT_FOUND", "message": "资源不存在"}})
                    return
            ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
            if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
                ctype += "; charset=utf-8"
            self._send(200, target.read_bytes(), ctype)

        def do_POST(self):
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            if not path.startswith("/api/"):
                self._json(404, {"ok": False, "error": {"code": "NOT_FOUND", "message": "未知接口"}})
                return
            action = path[len("/api/"):].strip("/")
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = 0
            if length > MAX_BODY:
                self._json(413, {"ok": False, "error": {"code": "TOO_LARGE", "message": "请求体过大"}})
                return
            raw = self.rfile.read(length) if length else b"{}"
            try:
                req = json.loads(raw.decode("utf-8") or "{}")
                if not isinstance(req, dict):
                    raise ValueError
            except (ValueError, UnicodeDecodeError):
                self._json(400, {"ok": False, "error": {"code": "BAD_JSON", "message": "请求不是合法 JSON"}})
                return
            token = req.get("token") or self.headers.get("X-Token")
            data = req.get("data") if isinstance(req.get("data"), dict) else req.get("data") or {}
            try:
                result = service.dispatch(action, token, data)
            except ApiError as exc:
                self._json(200, {"ok": False, "error": {"code": exc.code, "message": exc.message}})
            except Exception:  # noqa: BLE001
                self._json(200, {"ok": False, "error": {"code": "SERVER_ERROR", "message": "服务器内部错误"}})
            else:
                self._json(200, {"ok": True, "data": result})

    return Handler


class HttpApi:
    def __init__(self, service, port=8080, host="0.0.0.0", static_dir=None):
        self.static_dir = Path(static_dir) if static_dir else Path(__file__).resolve().parent.parent / "mobile"
        self.httpd = ThreadingHTTPServer((host, port), _make_handler(service, self.static_dir))
        self.httpd.daemon_threads = True

    def serve_forever(self):
        self.httpd.serve_forever()

    def shutdown(self):
        self.httpd.shutdown()
