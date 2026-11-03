"""TCP 服务器：每个连接一个线程，按行/帧读取 JSON 请求并回写应答。"""
import socket
import threading
import time
import traceback

from common.protocol import ApiError, ProtocolError, make_err, make_ok, recv_msg, send_msg


class TradeServer:
    def __init__(self, host: str, port: int, service, verbose: bool = True):
        self.host = host
        self.port = port
        self.service = service
        self.verbose = verbose
        self._stop = threading.Event()
        self._sock = None
        self._lock = threading.Lock()
        self._online = 0

    # ------------------------------------------------------------------ 生命周期
    def serve_forever(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((self.host, self.port))
        srv.listen(64)
        srv.settimeout(0.5)
        self._sock = srv
        self._log(f"服务已启动  tcp://{self.host}:{self.port}")
        self._log(f"AI 接口：{'已配置' if self.service.ai.available else '未配置（使用本地兜底）'}")
        try:
            while not self._stop.is_set():
                try:
                    conn, addr = srv.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                threading.Thread(target=self._handle, args=(conn, addr), daemon=True).start()
        except KeyboardInterrupt:
            self._log("收到中断信号，正在关闭…")
        finally:
            self._stop.set()
            try:
                srv.close()
            except OSError:
                pass
            self._log("服务已停止")

    def shutdown(self):
        self._stop.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass

    # ------------------------------------------------------------------ 连接处理
    def _handle(self, conn, addr):
        with self._lock:
            self._online += 1
            online = self._online
        self.log(f"客户端接入 {addr[0]}:{addr[1]}（在线 {online}）")
        conn.settimeout(None)
        try:
            with conn:
                while not self._stop.is_set():
                    try:
                        req = recv_msg(conn)
                    except ProtocolError as exc:
                        self.log(f"协议错误 {addr[0]}:{addr[1]} - {exc}")
                        break
                    if req is None:
                        break
                    self._dispatch(conn, req, addr)
        except OSError:
            pass
        finally:
            with self._lock:
                self._online -= 1
                online = self._online
            self.log(f"客户端断开 {addr[0]}:{addr[1]}（在线 {online}）")

    def _dispatch(self, conn, req, addr):
        rid = req.get("id") or 0
        action = str(req.get("action") or "")
        started = time.perf_counter()
        try:
            data = self.service.dispatch(action, req.get("token"), req.get("data") or {})
        except ApiError as exc:
            send_msg(conn, make_err(rid, exc.code, exc.message))
            self._trace(addr, action, "err", started, exc.code)
        except Exception:
            traceback.print_exc()
            send_msg(conn, make_err(rid, "SERVER_ERROR", "服务器内部错误，请稍后重试"))
            self._trace(addr, action, "err", started, "SERVER_ERROR")
        else:
            send_msg(conn, make_ok(rid, data))
            self._trace(addr, action, "ok", started, "")

    # ------------------------------------------------------------------ 日志
    def _trace(self, addr, action, status, started, code):
        if not self.verbose:
            return
        cost = (time.perf_counter() - started) * 1000
        if status == "ok":
            self.log(f"{addr[0]}:{addr[1]} {action:<20} ok    {cost:6.1f}ms")
        else:
            self.log(f"{addr[0]}:{addr[1]} {action:<20} {code:<6} {cost:6.1f}ms")

    def log(self, text: str):
        if self.verbose:
            print(time.strftime("[%H:%M:%S] ") + text, flush=True)

    def _log(self, text: str):
        print(time.strftime("[%H:%M:%S] ") + text, flush=True)
