#!/usr/bin/env python3
"""send python to the running Blender via hermes_bridge.

usage:
  echo 'result = bpy.context.scene.name' | python3 bridge_client.py
  echo '...' | python3 bridge_client.py --client hermes-izzy

--client sets the name shown in the Hermes N-panel's "Agent sessions" list.
it's a label, not auth. default: $HERMES_BRIDGE_CLIENT or "cli".
"""
import json
import argparse
import os
import socket
import sys

TOKEN_PATH = os.path.expanduser("~/.hermes/blender_bridge/token")


def run(code, host="127.0.0.1", port=8765, timeout=90, client=None):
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
    args = ap.parse_args()
    print(json.dumps(run(sys.stdin.read(), client=args.client), indent=2))
