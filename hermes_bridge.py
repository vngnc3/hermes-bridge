bl_info = {
    "name": "Hermes Bridge",
    "author": "hermes",
    "version": (0, 1, 0),
    "blender": (3, 6, 0),
    "location": "none (runs in background)",
    "description": "localhost exec bridge: run python inside the live session on the main thread",
    "category": "Development",
}

# localhost-only, token-gated. Anything that gets the token can run python as you.
# protocol: one JSON line {"token": ..., "code": ...} -> one JSON line reply.
# reply: {"ok": bool, "stdout": str, "result": repr(result) or null, "error": traceback or null}
# set `result = ...` in your code to get a value back.

import bpy
import contextlib
import io
import json
import os
import queue
import secrets
import socket
import threading
import traceback

HOST = "127.0.0.1"
PORT = 8765
TOKEN_PATH = os.path.expanduser("~/.hermes/blender_bridge/token")
TICK = 0.05          # main-thread pump interval, seconds
REQ_TIMEOUT = 60     # how long a request waits for the main thread

_jobs = queue.Queue()
_stop = threading.Event()
_server = None
_token = None
_ns = {"bpy": bpy, "__name__": "__hermes_bridge__"}  # persists across requests


def _load_token():
    os.makedirs(os.path.dirname(TOKEN_PATH), exist_ok=True)
    if not os.path.exists(TOKEN_PATH):
        fd = os.open(TOKEN_PATH, os.O_WRONLY | os.O_CREAT, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_hex(32))
    with open(TOKEN_PATH) as f:
        return f.read().strip()


def _exec_main(code):
    """Runs on Blender's main thread (called from the timer)."""
    buf = io.StringIO()
    _ns.pop("result", None)
    try:
        with contextlib.redirect_stdout(buf):
            exec(compile(code, "<hermes_bridge>", "exec"), _ns)
        return {"ok": True, "stdout": buf.getvalue(),
                "result": repr(_ns.get("result")) if "result" in _ns else None,
                "error": None}
    except Exception:
        return {"ok": False, "stdout": buf.getvalue(), "result": None,
                "error": traceback.format_exc()}


def _pump():
    """bpy.app.timers callback: drains queued jobs on the main thread."""
    while True:
        try:
            code, box, done = _jobs.get_nowait()
        except queue.Empty:
            break
        box.update(_exec_main(code))
        done.set()
    return None if _stop.is_set() else TICK


def _handle(conn):
    reply = {"ok": False, "error": "unknown"}
    try:
        conn.settimeout(10)
        data = b""
        while not data.endswith(b"\n"):
            chunk = conn.recv(65536)
            if not chunk:
                break
            data += chunk
            if len(data) > 5_000_000:
                raise ValueError("request too large")
        req = json.loads(data.decode("utf-8"))
        if not secrets.compare_digest(str(req.get("token", "")), _token):
            reply = {"ok": False, "error": "auth failed"}
        else:
            box, done = {}, threading.Event()
            _jobs.put((req["code"], box, done))
            if done.wait(REQ_TIMEOUT):
                reply = box
            else:
                reply = {"ok": False, "error": "timed out waiting for main thread"}
    except Exception as e:
        reply = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    try:
        conn.sendall((json.dumps(reply) + "\n").encode("utf-8"))
    finally:
        conn.close()


def _serve(srv):
    srv.settimeout(0.5)
    while not _stop.is_set():
        try:
            conn, _ = srv.accept()
        except socket.timeout:
            continue
        except OSError:
            break
        threading.Thread(target=_handle, args=(conn,), daemon=True).start()


def register():
    global _server, _token
    _stop.clear()
    _token = _load_token()
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))  # localhost only, never 0.0.0.0
    srv.listen(8)
    _server = srv
    threading.Thread(target=_serve, args=(srv,), daemon=True).start()
    bpy.app.timers.register(_pump, first_interval=TICK, persistent=True)
    print(f"[hermes_bridge] listening on {HOST}:{PORT} (token: {TOKEN_PATH})")


def unregister():
    _stop.set()
    if _server is not None:
        try:
            _server.close()
        except OSError:
            pass
    if bpy.app.timers.is_registered(_pump):
        bpy.app.timers.unregister(_pump)
    print("[hermes_bridge] stopped")


if __name__ == "__main__":
    register()
