# AGENTS.md

Context for any AI agent working in this repo or driving a Blender session through it.

## What this is

`hermes-bridge` is a localhost, token-gated bridge that lets an agent run Python
inside a Blender session the owner already has open. Read `README.md` first. It has
the owner rules, the protocol, and the trust model.

## Before you touch anything

1. Read `README.md`. Its safety rules apply to you.
2. Check the port the owner set in Blender (Edit > Preferences > Add-ons > Hermes Bridge). Default is 8765.
3. Run a read-only health check before any edit. See `skills/hermes-bridge/SKILL.md`.

## Hard rules

- Never install, upgrade, enable, or replace Blender or any add-on unless the owner explicitly asks.
- Never save the `.blend` (`bpy.ops.wm.save_mainfile()` or any other save) unless the owner explicitly asks.
- Never print, log, copy, or commit the token at `~/.hermes/blender_bridge/token`.
- Never bind the add-on to anything other than `127.0.0.1`, and never test on the owner's live port from a dev harness.
- If you're not sure a change is reversible, don't make it. Ask.

## Working on the repo itself

- Compile after every edit: `python3 -m py_compile hermes_bridge.py bridge_client.py`.
- Bump `bl_info["version"]` in `hermes_bridge.py` for every behavior change, and update the README in the same commit.
- Test with a stub `bpy` on a free port and scratch token paths. Never read or write the real token.
- The client and add-on share one protocol. New fields must be optional so old clients still work.
- Add-on notes from earlier sessions. Not re-run in this session, so treat them as leads to verify:
  - Preference `update=` callbacks run on the main thread while the server threads are live. Stop the old socket before binding the new one, and keep a bind error visible in the prefs and the panel.
  - `SO_REUSEADDR` doesn't let two live listeners share a port. A blocked port shows up as `Address already in use` at bind time, not at request time.
  - The sidebar panel needs a main-thread redraw tag (`area.tag_redraw()`) after the counts change. Check the exact API against Blender's docs before you rely on it. Without a redraw the panel can show stale counts until the mouse moves over it.
  - A stub `bpy` for tests needs at least: `app.version_string`, `app.timers` (register, is_registered, unregister, and a tick you drive), `utils.register_class` and `unregister_class`, `data.filepath`, `context.preferences.addons`, `context.window_manager.windows`, `types.Panel`, `types.AddonPreferences`, and `props.IntProperty`. Run the client in a thread and tick the stub timers from the main thread, or the test hangs.
  - Load the add-on with `importlib.util.spec_from_file_location` after putting the stub on `sys.modules["bpy"]`. Point the module's port and token path, and the client's token path, at scratch values so a test never touches `~/.hermes/blender_bridge/token`. Cover: default path, rebind after a preference change, blocked port (bind error surfaces, server stays down), recovery on a free port, auth failure, exception in user code, shutdown. Delete the scratch dir after the run.

## Modeling through the bridge

Lessons from a live blockout of a 50-part product model. Applies to any build script you run through the bridge.

- **One unit at the boundary.** Keep scene math in metres (Blender's default). Convert once at input and output with a named constant (`MM = 0.001`). Put the unit in every readback key (`_mm`). A local offset written as `0.5` where mm was meant is 0.5 m. It read back as about 507 mm, and the geometry was fine. When a readback looks absurd, check the units in your own script before you blame the model.
- **Put the spec envelope in the build as an assert.** Compute the planned geometry from the spec numbers and check the max height and footprint before the first mutation. Don't leave the check to a readback someone reads later.
- **State the method next to any precision number.** "Measured from a 1000 px photo" and "eyeballed from a photo, about 1 mm" are different claims. Check that the measurement tool exists (for example `import PIL`) before you use it. In this environment it didn't.
- **Vision answers yes/no only.** Use it for "is the whole object in frame" and "is this part visible". Don't turn its numbers into geometry. The same image got "jagged" in one pass and "clean" in another.
- **Tag provenance on every object you create.** Set `obj["provenance"]` to `spec`, `photo`, or `guess`, and add a `source` note when it's not a spec. Otherwise guessed dimensions look identical to measured ones in the file.
- **Don't attribute a state flag without checking.** If a flag like `bpy.data.is_dirty` changes and you don't know why, say so. Don't infer that the owner saved.

## Skills

Agent-specific skill files live in `skills/`. A harness that supports skills can load
`skills/hermes-bridge/SKILL.md`. Harnesses that don't can read it as plain
instructions.
