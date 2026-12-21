# hermes-bridge

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](https://github.com/the-shop/mitnc/blob/main/LICENSE)

![hermes-bridge](images/header.jpg)

> **Read this first.** This bridge gives an agent full Python access to a running
> Blender session. That is effectively unrestricted control over your project.
>
> - Only use this if you understand Blender yourself: the scene graph, data-blocks,
>   collections, materials, and how the undo stack works.
> - Access to the `bpy` API from outside the GUI is as dangerous as letting an
>   agent run arbitrary code on your machine. A single bad call can delete objects,
>   overwrite materials, or wipe data-blocks. Some of those mistakes cannot be undone,
>   especially once the file is saved.
> - Assume the owner installed Blender and chose the version themselves. **Agents must
>   never install, upgrade, or replace Blender.** If Blender is missing or the wrong
>   version, stop and ask the owner.
> - The owner must understand what add-ons and extensions are in Blender. An add-on
>   runs Python code inside Blender with the same permissions as the user. Enabling
>   this one means running it. Only install it from a source you trust, read the code
>   first, and disable it when you're done.
> - Keep your project saved elsewhere before letting any agent touch it. Use a fork or
>   a copy for experiments.

A localhost bridge that lets an external agent run Python inside a live Blender
session you already have open. The Blender GUI updates as code runs. Nothing is
written to your `.blend` unless you save.

## Why this and not Blender MCP

There are already good Blender integrations for AI agents. The main one is
[mcp-for-blender](https://github.com/ahujasid/mcp-for-blender) (formerly
`blender-mcp`), an MCP server plus a Blender add-on that listens on port 9876.
Several forks and copies of the same idea exist. This project makes different
choices on purpose. It's for someone who uses Blender every day and wants the
agent to work the way that person already works, not the way a tool vendor
decided.

| | hermes-bridge | MCP for Blender (and forks) |
|---|---|---|
| Path to Blender | Agent → localhost socket → add-on, one hop | Agent → MCP server (uvx) → socket → add-on, two hops |
| Interface the agent sees | Raw `bpy`. The agent writes Python and runs it | A fixed set of tools (create, modify, material, multi-angle views, render, asset search) |
| Who decides how a job is done | The owner, through their own scripts, `AGENTS.md`, and scene conventions | The tool author. Whatever the tool doesn't expose isn't reachable |
| Bundled integrations | None. No asset-library, AI-model, or telemetry services | Poly Haven, Sketchfab, Poly Pizza, Meshy, Tripo, Hyper3D, Hunyuan3D, World Labs; opt-in telemetry |
| Install footprint | One add-on file plus one stdlib-only client script. No package manager on the Blender side | Python package via uvx, MCP client config edits, add-on install |
| Client config | None. Any agent that can run a shell command can use it | Per-client MCP config for Claude, Codex, Cursor, VS Code, and others |
| Session visibility | Sidebar panel: server state, token state, request counts, connected agent sessions | Sidebar tab with a start-server button |
| Port | Configurable in add-on preferences, default 8765 | Fixed default 9876 |
| Trust model | Localhost only, token-gated, single user. Anyone with the token has full bpy access | Localhost socket. Check its add-on source for auth before relying on it |

Things to know before you pick this over MCP:

- **Pros of this approach.** The agent has the full Blender API, so there's no
  capability ceiling set by a tool list. You control the code that runs, the naming,
  the collections, and the cleanup. Nothing is sent to a third-party service.
  Your local conventions and your `AGENTS.md` are what the agent follows, not a
  vendor's defaults.
- **Costs of this approach.** The agent has to know `bpy`. A weaker model will
  make more version-specific mistakes, and this repo's README, `AGENTS.md`, and
  `skills/hermes-bridge/` carry those lessons instead of the tool. There are no
  built-in asset libraries or AI model generation. Visual checks are whatever
  you script yourself (a test render to a scratch PNG, for example), not
  dedicated tools. The bridge is single-user, and its one credential is a token
  file you rotate by hand (delete `~/.hermes/blender_bridge/token` and re-enable
  the add-on).
- **If you want a turnkey, tool-based setup** with asset libraries, use the MCP
  project. If you want an agent to script your scene in the same way you would,
  and you're comfortable reading Python, use this.

## Files

- `hermes_bridge.py`: Blender add-on (v0.3.0). Starts a localhost TCP server and
  runs incoming code on Blender's main thread through a `bpy.app.timers` pump.
  The Python namespace persists across requests, so `bpy` and any variables you
  set stick around until Blender restarts. Adds:
  - **Preferences > Add-ons > Hermes Bridge**: the port (default 8765). Changing it
    rebinds the server right away. A bind failure is shown in the prefs and the panel.
  - **View3D sidebar (N) > Hermes**: server state and uptime, token state (exists,
    mode 600), request, error and auth-failure counts, the last error, the open
    `.blend` path, and a list of agent sessions. A session counts as "connected" if
    it sent a request in the last 30 seconds.
- `bridge_client.py`: terminal client. Reads Python from stdin, sends it to the
  bridge, prints the JSON reply. Stdlib only.

## For AI agents and skill harnesses

- `AGENTS.md` is the entry point for any agent working in this repo or driving a session.
- `skills/hermes-bridge/SKILL.md` is a harness-neutral skill: health check, call
  pattern, edit procedure, and the no-save rule. Harnesses that load skills can
  install it from this folder. Harnesses that don't can read it as plain instructions.
- `skills/hermes-bridge/references/` holds the longer notes the skill points to:
  camera framing and node-graph tracing, surface shading (glass, cladding, grime,
  reflection checks), architecture modeling against an envelope, and CC0 textures.
  `skills/hermes-bridge/templates/` holds the helper scripts those notes reference.
- Installing a skill into a harness is the owner's call, the same as installing the
  add-on. Agents don't do it unasked.

## Install

The owner installs this. Agents don't.

1. Blender 3.6+ (tested on 5.3, macOS).
2. Edit > Preferences > Add-ons > Install from Disk > pick `hermes_bridge.py`,
   then enable "Hermes Bridge". (Blender 4.2+ may use the extensions UI.)
3. On first enable, the add-on creates a token at
   `~/.hermes/blender_bridge/token` (mode 600).
4. Optional: change the port in the add-on preferences. The default is 8765.
5. To update after pulling this repo, reinstall `hermes_bridge.py` from disk and
   re-enable the add-on (or restart Blender). Blender loads its installed copy,
   not this repo.

## Use

```
echo 'result = bpy.context.scene.name' | python3 bridge_client.py
echo '...' | python3 bridge_client.py --client my-agent    # label for the panel
echo '...' | python3 bridge_client.py --port 9000          # match a changed port
```

Reply is one JSON object: `{"ok": bool, "stdout": str, "result": repr or null,
"error": traceback or null}`. Set `result = ...` in your code to return a value.
Multi-line code works through a heredoc.

Client settings can also come from the environment: `HERMES_BRIDGE_PORT` for the
port and `HERMES_BRIDGE_CLIENT` for the session label. The flags win over the
environment.

## Protocol

One JSON line in: `{"token": "...", "code": "...", "client": "optional label"}`.
One JSON line out: `{"ok", "stdout", "result", "error"}`.
`client` is optional and only used for the panel's session list. It is a label,
not authentication. Requests time out after 60s waiting for the main thread, so
split long jobs.

## Rules for any agent or owner using this

- Agents: before working on any new file in a project, check whether `AGENTS.md`
  exists in that project folder. If it does, read it first for project context and
  technical conventions. Follow it unless the owner says otherwise.

- Agents: never install, upgrade, or replace Blender, and never install or enable
  add-ons on the owner's behalf without an explicit request. Ask first.
- Agents: if you're not sure a change is reversible, don't make it. Ask the owner.
- Owners: keep a backup of the project file before a session.

- Start with a read-only query and confirm `bpy.data.filepath` is the file you mean.
- Edits change the in-memory scene only. The viewport updates; the disk file does not.
- Do not save (`bpy.ops.wm.save_mainfile()` or any other save) unless the owner
  explicitly asks. A save can overwrite unsaved GUI work.
- Make small, reversible changes and report them, so the owner can Ctrl+Z.
- If the connection is refused, the add-on is off, Blender is closed, or the port
  doesn't match. Ask the owner to enable it or check the port. Don't try to launch
  Blender yourself.
- Scripts run with full Python and no sandbox. Keep them scoped to the request.
- Never print, log, copy, or commit the token. It is local to the owner's machine.
- Check the Blender version before using version-specific API names. Input names
  and operator kwargs change between versions (e.g. `Specular` is not a Principled
  input in 5.3; `create_monkey` takes no `size`).

## Security

- Binds to 127.0.0.1 only. Never change this to 0.0.0.0. The port preference only
  changes the port, not the address.
- Token-gated, but anyone with the token can run arbitrary Python as the Blender
  user. Treat it like a password.
- Single user. Requests run one at a time on Blender's main thread. There is no
  isolation or scheduling between clients; session labels are informational only.
- The panel and the session list are for visibility. They don't enforce anything.

## Status

Current version: 0.3.0 (`bl_info` and this README agree).

- **Live session (Blender 5.3.0, macOS):** read-only queries; scene and object
  inspection; materials, collections, and scatter; a 50-part blockout rebuilt by
  name prefix with count readback; Cycles and Workbench previews with settings
  restored in a `finally`; camera projection checks; Principled BSDF input names
  on 5.3.
- **Live add-on (Blender 5.3.0, macOS):** the sidebar panel class is registered,
  add-on preferences expose the port, changing it rebinds the listener
  immediately (tested 8765 -> 8799 -> 8765, with calls served on both), and
  client labels appear in the live session list.
- **Stub `bpy` (not a live Blender):** default and changed port, blocked-port
  bind failure and recovery, client flag, and environment overrides.
- **Not verified:** undo behavior of bridge-made edits, behavior across Blender
  restarts, the sidebar panel's on-screen drawing in a real Blender UI (its data
  path is live-tested), Blender versions other than 5.3, Windows/Linux.
  `bpy.data.is_dirty` is not a reliable save-state signal: it read False after
  in-memory edits in one session and True after edits in another, cause unknown.

## Future owners and agents

If you're picking this up:

1. Read this README and the add-on header before running anything.
2. Confirm the add-on is installed and enabled in the owner's Blender, and check
   which port the owner set.
3. Run the health check first (`bpy.context.scene.name`).
4. Don't commit or share the token file.
5. Keep the localhost-only bind. If you need remote access, use a separate
   authenticated channel. Don't just widen this one.

## License

[MIT + NO CLAUDE License (MITNC-1.0)](LICENSE) — MIT-style terms for everyone
except Anthropic, PBC, its affiliates, and the systems and pipelines it controls.
`SPDX-License-Identifier: LicenseRef-MITNC-1.0`. Source-available; not OSI open
source because the exclusion targets a named organization.
