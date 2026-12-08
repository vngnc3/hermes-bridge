#!/usr/bin/env python3
"""send python to the running Blender via hermes_bridge.

usage:
  echo 'result = bpy.context.scene.name' | python3 bridge_client.py
"""
import json
import os
import socket
import sys

TOKEN_PATH = os.path.expanduser("~/.hermes/blender_bridge/token")


def run(code, host="127.0.0.1", port=8765, timeout=90):
    with open(TOKEN_PATH) as f:
        token = f.read().strip()
    s = socket.create_connection((host, port), timeout=timeout)
    try:
        s.sendall((json.dumps({"token": token, "code": code}) + "\n").encode("utf-8"))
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
    print(json.dumps(run(sys.stdin.read()), indent=2))
