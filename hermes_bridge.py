# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 izzy

bl_info = {
    "name": "Hermes Bridge",
    "author": "hermes",
    "version": (0, 3, 0),
    "blender": (3, 6, 0),
    "location": "View3D sidebar (N) > Hermes; Preferences > Add-ons > Hermes Bridge",
    "description": (
        "Lets an external AI agent run Python inside this live Blender session over a "
        "localhost-only, token-gated socket. Code runs on the main thread, so the viewport "
        "updates as it runs and nothing is written to disk. Sidebar panel shows server state, "
        "token status, request counts and connected agent sessions. Port is configurable "
        "in add-on preferences (default 8765). Anyone with the token gets full bpy access."
    ),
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
import stat
import threading
import time
import traceback

HOST = "127.0.0.1"
DEFAULT_PORT = 8765
MIN_PORT, MAX_PORT = 1024, 65535   # no privileged ports
_port = DEFAULT_PORT               # port the server is bound to right now
TOKEN_PATH = os.path.expanduser("~/.hermes/blender_bridge/token")
TICK = 0.05          # main-thread pump interval, seconds
REQ_TIMEOUT = 60     # how long a request waits for the main thread
ACTIVE_WINDOW = 30   # a session counts as "connected" if it sent a request this recently
MAX_SESSIONS = 32    # cap on remembered client names
ANON = "anonymous"   # session name for clients that don't send one

_jobs = queue.Queue()
_stop = threading.Event()          # stops the main-thread pump on unregister
_server = None
_token = None
_ns = {"bpy": bpy, "__name__": "__hermes_bridge__"}  # persists across requests

# status state. written from server threads and the main-thread pump, read by the panel.
_lock = threading.Lock()
_started_at = None
_bind_error = None
_totals = {"requests": 0, "errors": 0, "auth_failures": 0,
           "last_request": None, "last_error": None}
_sessions = {}       # client name -> {name, addr, first_seen, last_seen, requests, errors}
_dirty = False       # set when state changes, so the panel redraws on the next tick
_last_redraw = 0.0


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
    _redraw_panels(time.monotonic())
    return None if _stop.is_set() else TICK


# ---- status bookkeeping (called from server threads) ----

def _client_name(v):
    if not isinstance(v, str):
        return None
    v = "".join(ch for ch in v.strip() if ch.isprintable())[:48]
    return v or None


def _last_line(text):
    lines = (text or "").strip().splitlines()
    return lines[-1][:120] if lines else None


def _peer(conn):
    try:
        return conn.getpeername()[0]
    except OSError:
        return "?"


def _note_failure(addr, msg):
    """request that never reached the namespace (bad json, oversize, etc)."""
    global _dirty
    with _lock:
        _totals["errors"] += 1
        _totals["last_request"] = time.time()
        _totals["last_error"] = f"{addr}: {msg}"[:160]
        _dirty = True


def _note_auth_failure(addr):
    global _dirty
    now = time.time()
    with _lock:
        _totals["auth_failures"] += 1
        _totals["last_request"] = now
        _totals["last_error"] = f"auth failed from {addr}"
        _dirty = True


def _note_request(name, addr, reply):
    """authenticated request that reached the main thread (or timed out)."""
    global _dirty
    now = time.time()
    ok = bool(reply.get("ok"))
    key = name or ANON
    with _lock:
        _totals["requests"] += 1
        _totals["last_request"] = now
        if not ok:
            _totals["errors"] += 1
            _totals["last_error"] = _last_line(reply.get("error")) or "error"
        s = _sessions.get(key)
        if s is None:
            if len(_sessions) >= MAX_SESSIONS:
                oldest = min(_sessions, key=lambda k: _sessions[k]["last_seen"])
                del _sessions[oldest]
            s = _sessions[key] = {"name": key, "addr": addr, "first_seen": now,
                                  "last_seen": now, "requests": 0, "errors": 0}
        s["addr"] = addr
        s["last_seen"] = now
        s["requests"] += 1
        if not ok:
            s["errors"] += 1
        _dirty = True


def _snapshot():
    """copy of everything the panel shows. main thread only (reads bpy + _ns)."""
    now = time.time()
    running = _server is not None
    with _lock:
        totals = dict(_totals)
        sessions = [dict(s) for s in _sessions.values()]
        bind_error = _bind_error
        started = _started_at
    for s in sessions:
        s["idle"] = now - s["last_seen"]
        s["connected"] = s["idle"] < ACTIVE_WINDOW
    sessions.sort(key=lambda s: s["last_seen"], reverse=True)
    return {
        "running": running,
        "bind_error": bind_error,
        "address": f"{HOST}:{_port}",
        "uptime": (now - started) if (running and started) else None,
        "token": _token_status(),
        "namespace_vars": len([k for k in _ns if not k.startswith("__") and k not in ("bpy", "result")]),
        "filepath": bpy.data.filepath or "(unsaved)",
        "blender": bpy.app.version_string,
        "totals": totals,
        "sessions": sessions,
    }


def _token_status():
    try:
        mode = stat.S_IMODE(os.stat(TOKEN_PATH).st_mode)
    except OSError:
        return "missing"
    return "ok (600)" if mode == 0o600 else f"loose perms ({oct(mode)})"


def _redraw_panels(now):
    """tag the N-panel regions so status stays live. at most ~1 Hz when idle."""
    global _dirty, _last_redraw
    if not (_dirty or now - _last_redraw >= 1.0):
        return
    _dirty = False
    _last_redraw = now
    try:
        windows = bpy.context.window_manager.windows
    except Exception:
        return
    for win in windows:
        for area in win.screen.areas:
            if area.type != "VIEW_3D":
                continue
            for region in area.regions:
                if region.type == "UI":
                    region.tag_redraw()


def _handle(conn):
    reply = {"ok": False, "error": "unknown"}
    addr = _peer(conn)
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
            _note_auth_failure(addr)
        else:
            name = _client_name(req.get("client"))
            box, done = {}, threading.Event()
            _jobs.put((req["code"], box, done))
            if done.wait(REQ_TIMEOUT):
                reply = box
            else:
                reply = {"ok": False, "error": "timed out waiting for main thread"}
            _note_request(name, addr, reply)
    except Exception as e:
        reply = {"ok": False, "error": f"{type(e).__name__}: {e}"}
        _note_failure(addr, reply["error"])
    try:
        conn.sendall((json.dumps(reply) + "\n").encode("utf-8"))
    finally:
        conn.close()


def _serve(srv):
    srv.settimeout(0.5)
    while True:
        try:
            conn, _ = srv.accept()
        except socket.timeout:
            continue
        except OSError:   # socket closed by _stop_server
            break
        threading.Thread(target=_handle, args=(conn,), daemon=True).start()


class HERMES_PT_bridge(bpy.types.Panel):
    bl_label = "Hermes Bridge"
    bl_idname = "HERMES_PT_bridge"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Hermes"

    def draw(self, context):
        s = _snapshot()
        col = self.layout.column(align=True)

        box = col.box()
        if s["running"]:
            box.label(text="Server: listening", icon="CHECKMARK")
            box.label(text=f"{s['address']}  up {_fmt_dur(s['uptime'])}")
        elif s["bind_error"]:
            box.label(text="Server: failed to start", icon="ERROR")
            box.label(text=s["bind_error"][:70])
        else:
            box.label(text="Server: stopped", icon="CANCEL")
        box.label(text=f"token: {s['token']}", icon="LOCKED")
        box.label(text=f"namespace: {s['namespace_vars']} vars", icon="CONSOLE")
        box.label(text=f"blender {s['blender']}")
        path = s["filepath"]
        box.label(text=(path if len(path) <= 40 else "..." + path[-37:]), icon="FILE_BLEND")

        t = s["totals"]
        box = col.box()
        box.label(text=f"requests {t['requests']}  errors {t['errors']}  auth fails {t['auth_failures']}",
                  icon="TIME")
        if t["last_request"]:
            box.label(text=f"last request {_fmt_dur(time.time() - t['last_request'])} ago")
        if t["last_error"]:
            box.label(text=t["last_error"][:70], icon="ERROR")

        box = col.box()
        box.label(text="Agent sessions", icon="LINKED")
        if not s["sessions"]:
            box.label(text="none seen since start")
        for ss in s["sessions"][:8]:
            if ss["connected"]:
                state, icon = "connected", "LINKED"
            else:
                state, icon = f"idle {_fmt_dur(ss['idle'])}", "UNLINKED"
            box.label(text=f"{ss['name']}: {state}, {ss['requests']} req, {ss['errors']} err", icon=icon)
        box.label(text=f"connected = request in last {ACTIVE_WINDOW}s")


def _fmt_dur(sec):
    if sec is None:
        return "-"
    sec = int(sec)
    if sec < 60:
        return f"{sec}s"
    if sec < 3600:
        return f"{sec // 60}m"
    return f"{sec // 3600}h {(sec % 3600) // 60}m"


def _prefs():
    try:
        return bpy.context.preferences.addons[__name__].preferences
    except (KeyError, AttributeError):
        return None


def _configured_port():
    p = _prefs()
    return int(p.port) if p is not None else DEFAULT_PORT


def _start_server():
    global _server, _token, _started_at, _bind_error, _port
    _port = _configured_port()
    _bind_error = None
    try:
        _token = _load_token()
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((HOST, _port))  # localhost only, never 0.0.0.0
        srv.listen(8)
        _server = srv
        _started_at = time.time()
        threading.Thread(target=_serve, args=(srv,), daemon=True).start()
        print(f"[hermes_bridge] listening on {HOST}:{_port} (token: {TOKEN_PATH})")
    except Exception as e:
        # keep the panel up so the failure is visible instead of a silent add-on error
        _server = None
        _started_at = None
        _bind_error = f"{type(e).__name__}: {e}"
        print(f"[hermes_bridge] failed to start on port {_port}: {_bind_error}")


def _stop_server():
    global _server, _started_at
    if _server is not None:
        try:
            _server.close()
        except OSError:
            pass
    _server = None
    _started_at = None


def _on_port_update(self, context):
    """preference callback (main thread): rebind to the new port."""
    global _dirty
    _stop_server()
    _start_server()
    with _lock:
        _dirty = True


class HermesBridgePreferences(bpy.types.AddonPreferences):
    bl_idname = __name__

    port: bpy.props.IntProperty(
        name="Port",
        description="localhost port the bridge listens on. changing it rebinds the server "
                    "immediately. clients must use the same port (bridge_client.py --port)",
        default=DEFAULT_PORT,
        min=MIN_PORT,
        max=MAX_PORT,
        update=_on_port_update,
    )

    def draw(self, context):
        col = self.layout.column()
        col.prop(self, "port")
        col.label(text=f"default {DEFAULT_PORT}. bound to {HOST} only.")
        if _bind_error:
            col.label(text=f"last bind failed: {_bind_error[:80]}", icon="ERROR")
        col.label(text="clients: --port N or HERMES_BRIDGE_PORT=N", icon="INFO")


def register():
    global _dirty
    _stop.clear()
    bpy.utils.register_class(HermesBridgePreferences)
    bpy.utils.register_class(HERMES_PT_bridge)
    _start_server()
    bpy.app.timers.register(_pump, first_interval=TICK, persistent=True)


def unregister():
    _stop.set()
    _stop_server()
    if bpy.app.timers.is_registered(_pump):
        bpy.app.timers.unregister(_pump)
    for cls in (HERMES_PT_bridge, HermesBridgePreferences):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass
    print("[hermes_bridge] stopped")


if __name__ == "__main__":
    register()
