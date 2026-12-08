# hermes-bridge

A small localhost bridge that lets an external agent run Python inside a live
Blender session. It's the "realtime" route: the Blender GUI updates as code runs,
no file writes involved.

## Files

- `hermes_bridge.py`: Blender add-on. Starts a TCP server on `127.0.0.1:8765`
  and runs incoming code on Blender's main thread through a `bpy.app.timers`
  pump. The Python namespace persists across requests, so `bpy` and any variables
  you set stick around until Blender restarts.
- `bridge_client.py`: terminal client. Reads Python from stdin, sends it to the
  bridge, prints the JSON reply.

## Install

1. Blender 3.6+ (tested on 5.3, macOS).
2. Edit > Preferences > Add-ons > Install from Disk > pick `hermes_bridge.py`,
   then enable "Hermes Bridge". (Blender 4.2+ may use the extensions UI.)
3. On first enable, the add-on creates a token at
   `~/.hermes/blender_bridge/token` (mode 600).

## Use

```
echo 'result = bpy.context.scene.name' | python3 bridge_client.py
```

Reply is one JSON object: `{"ok": bool, "stdout": str, "result": repr or null,
"error": traceback or null}`. Set `result = ...` in your code to return a value.
Multi-line code works through a heredoc.

## Protocol

One JSON line in: `{"token": "...", "code": "..."}`.
One JSON line out: `{"ok", "stdout", "result", "error"}`.
Requests time out after 60s waiting for the main thread, so split long jobs.

## Rules for any agent or owner using this

- Start with a read-only query and confirm `bpy.data.filepath` is the file you mean.
- Edits change the in-memory scene only. The viewport updates; the disk file does not.
- Do not save (`bpy.ops.wm.save_mainfile()` or any other save) unless the owner
  explicitly asks. A save can overwrite unsaved GUI work.
- Make small, reversible changes and report them, so the owner can Ctrl+Z.
- If the connection is refused, the add-on is off or Blender is closed. Ask the
  owner to enable it. Don't try to launch Blender yourself.
- Scripts run with full Python and no sandbox. Keep them scoped to the request.
- Never print, log, copy, or commit the token. It is local to the owner's machine.
- Check the Blender version before using version-specific API names. Input names
  and operator kwargs change between versions (e.g. `Specular` is not a Principled
  input in 5.3; `create_monkey` takes no `size`).

## Security

- Binds to 127.0.0.1 only. Never change this to 0.0.0.0.
- Token-gated, but anyone with the token can run arbitrary Python as the Blender
  user. Treat it like a password.
- Single user. No queueing across multiple clients beyond the main-thread timer.

## Status

- Verified: read-only queries against a live session; scene and object inspection;
  material creation and assignment; rock scatter via ray_cast; collection
  reorganization and object deletion on Blender 5.3.
- Not verified: behavior across Blender restarts, undo behavior of bridge-made
  edits, Blender versions other than 5.3, Windows/Linux.

## Future owners and agents

If you're picking this up:

1. Read this README and the add-on header before running anything.
2. Confirm the add-on is installed and enabled in the owner's Blender.
3. Run the health check first (`bpy.context.scene.name`).
4. Don't commit or share the token file.
5. Keep the localhost-only bind. If you need remote access, use a separate
   authenticated channel. Don't just widen this one.
