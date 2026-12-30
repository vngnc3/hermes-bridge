#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 izzy
"""send python to the running Blender via hermes_bridge.

usage:
  echo 'result = bpy.context.scene.name' | python3 bridge_client.py
  echo '...' | python3 bridge_client.py --client my-agent
  echo '...' | python3 bridge_client.py --port 9000

--port must match the port set in Blender's add-on preferences (default 8765).
env HERMES_BRIDGE_PORT works too; --port wins over the env var.

--client sets the name shown in the Hermes N-panel's "Agent sessions" list.
it's a label, not auth. default: $HERMES_BRIDGE_CLIENT or "cli".
"""
import json
import argparse
import os
import socket
import sys

TOKEN_PATH = os.path.expanduser("~/.hermes/blender_bridge/token")


DEFAULT_PORT = 8765


def default_port():
    try:
        return int(os.environ.get("HERMES_BRIDGE_PORT", DEFAULT_PORT))
    except ValueError:
        return DEFAULT_PORT


def run(code, host="127.0.0.1", port=None, timeout=90, client=None):
    port = port or default_port()
    with open(TOKEN_PATH) as f:
        token = f.read().strip()
    client = client or os.environ.get("HERMES_BRIDGE_CLIENT") or "cli"
    s = socket.create_connection((host, port), timeout=timeout)
    try:
        s.sendall((json.dumps({"token": token, "code": code, "client": client}) + "\n").encode("utf-8"))
        data = b""
        while not data.endswith(b"\n"):
            chunk = s.recv(65536)
            if not chunk:
                break
            data += chunk
    finally:
        s.close()
    return json.loads(data.decode("utf-8"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="send python to the running Blender via hermes_bridge")
    ap.add_argument("--client", help="session label shown in the N-panel")
    ap.add_argument("--port", type=int, help="bridge port (default: $HERMES_BRIDGE_PORT or 8765)")
    args = ap.parse_args()
    print(json.dumps(run(sys.stdin.read(), port=args.port, client=args.client), indent=2))
