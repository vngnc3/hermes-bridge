---
name: hermes-bridge
description: Use when driving the owner's live Blender session over the hermes-bridge localhost socket. Covers health checks, safe edits, and the no-save rule.
---

# hermes-bridge

## What it is

A Blender add-on (`hermes_bridge.py`) that runs a localhost, token-gated socket server
inside the owner's live Blender. The client (`bridge_client.py`) sends Python, and the
add-on runs it on Blender's main thread. Edits change the in-memory scene. The disk
file doesn't change unless someone saves.

- Address: `127.0.0.1` only. Port from the owner's add-on preferences (default 8765).
- Token: the owner's local token file. The client reads it. Never print, log, paste, or copy it.
- The owner installs and enables the add-on. You don't.

## Calling it

```
echo 'result = bpy.context.scene.name' | python3 bridge_client.py --client <your-agent-name>
```

- `--client NAME` labels your session in the owner's sidebar panel (View3D > N > Hermes).
- `--port N` must match the owner's port. Env `HERMES_BRIDGE_PORT` works too.
- Multi-line code: pipe a heredoc with a quoted delimiter (`<<'EOF'`).
- Reply is JSON: `{ok, stdout, result, error}`. Set `result = ...` to return a value.
- Requests time out after 60 seconds. Split long jobs into several calls.
- The Python namespace persists across calls until Blender restarts.

## Procedure

1. **Health check first.** Read-only. Confirm `ok: true` and `bpy.data.filepath` is the file the owner means.
2. **Inventory before edits.** Object names, transforms, collections, materials, and the target's `dimensions`. Confirm the target by name.
3. **One heredoc script per build step.** Resolve every node, socket, and object into variables first, then mutate. An exception mid-script leaves earlier lines applied.
4. **Idempotent scripts.** Fetch-or-create by fixed name. Clear old instances before rebuilding. Don't re-run a full build on a half-built graph. List what was created by name prefix, then clean up, then rerun.
5. **Verify the count you asked for.** `ok: true` alone isn't proof.
6. **Report every change** so the owner can Ctrl+Z.

## Rules

- Never save (`save_mainfile` or any other save) unless the owner explicitly asks.
- Don't install, enable, upgrade, or replace Blender or add-ons without an explicit request.
- Don't delete or hide hero objects without confirming with the owner.
- If the connection is refused, the add-on is off, Blender is closed, or the port is wrong. Ask the owner. Don't launch Blender yourself.
- If the port is in use (`Address already in use`), tell the owner. Don't pick another port or kill processes.

## Pitfalls (Blender API)

- Operator kwargs and input names change between versions. Check the signature in the traceback instead of guessing. Read `bsdf.inputs.keys()` before touching a Principled BSDF.
- Bounding boxes are local space. Transform with `matrix_world` before world placement.
- Raycasts: `obj.evaluated_get(depsgraph).ray_cast`, with origin and direction in local space (`matrix_world.inverted()`). Start above the surface and cast down.
- Object scale changes surface height. Place from the ray hit, not a fixed z.
- Share one mesh across instances (`bpy.data.objects.new(name, mesh)`). Don't copy per instance.
- Node sockets: select by `identifier`, not name, for Mix nodes. Print `[(s.identifier, s.name) for s in node.inputs]` before linking to an untouched node.
- `links.new` doesn't dedupe. Check `nt.links` for an existing from/to pair first.

## Test renders (for looks)

1. Render with `write_still=True` to a scratch PNG. Don't read `Render Result` from the bridge. Its pixels come back empty.
2. Load it with `bpy.data.images.load(path, check_existing=False)`.
3. Blender rows are bottom-up. Row 0 is the bottom of the frame.
4. Save render settings first, restore them in a `finally`, and remove the loaded image.
5. Pixel numbers alone don't prove direction. Pair them with a visual check.
