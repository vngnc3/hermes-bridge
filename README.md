# hermes-bridge

[![License: AGPL-3.0-only](https://img.shields.io/badge/License-AGPL--3.0--only-blue.svg)](LICENSE)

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

## USP for an established studio

For a studio with a technical director, established scene conventions, and
in-house Blender tools, hermes-bridge provides a direct, convention-preserving
path from an agent to a live Blender session. Workflow instructions can stay in
repo-local files, and scripts can call existing studio Python tools without
adapting each one to an upstream MCP tool registry.

Raw Python access is not the differentiator. Both
[MCP for Blender](https://github.com/ahujasid/mcp-for-blender) and
[Blender Lab MCP](https://projects.blender.org/lab/blender_mcp) expose arbitrary
code execution. The distinction is operational: a small core runtime, a direct
client, and no upstream MCP server, tool registry, or bundled initial prompt in
the bridge path.

### What the TD gains

- **Repo-local conventions.** `AGENTS.md` and `skills/hermes-bridge/` can live
  beside project code and go through the studio's normal git review. The harness
  must load and follow them; they are guidance, not enforcement. Blender Lab also
  ships prompt-based convention guidance, so the difference is where the guidance
  lives and how much upstream machinery is involved.
- **Less wrapper work for in-house tools.** Sent scripts can import studio
  packages and call existing functions and operators directly. Those packages and
  their dependencies must already be importable by Blender's Python; the bridge
  does not provision them. Both MCP alternatives also allow generic code to import
  in-house modules, so the benefit is avoiding duplicate MCP schemas and wrappers,
  not exclusive API access.
- **A small core change surface.** `hermes_bridge.py` and `bridge_client.py` are
  the core runtime. There is no separate MCP server, bundled updater, telemetry,
  or asset/cloud service. Updates require a manual add-on reinstall/re-enable.
  Optional skill documentation and helper templates are separate, and arbitrary
  scripts still have full network access.
- **Live-session continuity.** The persistent Python namespace and current GUI
  scene let a TD or artist move between inspection, edits, and readback without
  recreating context in a separate background process.
- **A simple transport boundary.** The host is fixed to `127.0.0.1`; the port is
  configurable. A shared token gates access, but it travels over unencrypted TCP
  and grants full Python execution as the Blender OS user.

### Comparison

Sources checked on 2026-12-26: the
[MCP for Blender README](https://raw.githubusercontent.com/ahujasid/mcp-for-blender/main/README.md)
and the [Blender Lab source](https://projects.blender.org/lab/blender_mcp) at
commit `dbbf836ad4b1025f14a2b3b504c43903f39e0b04`. Blender Lab's offering is an
official Lab project with a separate add-on and MCP server.

| Concern | hermes-bridge | MCP for Blender | Blender Lab MCP |
|---|---|---|---|
| Code execution | Arbitrary Python in the current live GUI session | Managed tools plus `execute_blender_code` in the live session | Arbitrary Python in the live session and in separate background Blender processes, plus structured tools |
| Convention and tool layer | Repo-local `AGENTS.md` and skill; direct client | Upstream managed tools and integrations, plus arbitrary code | Bundled `prompts.yml`, auto-discovered tool modules, and API/manual data, plus arbitrary code |
| In-house Python | Direct import when installed in Blender's Python | Also possible through generic code execution | Also possible through generic code execution, subject to its weak sandbox |
| Core footprint and change | Two core files; manual updates; no MCP process, bundled services, or telemetry | Separate MCP server, add-on, and client config; external integrations, update check, and minimal usage telemetry by default | Separate extension and Python package with bundled prompts, documentation, and tools |
| Transport and execution guards | Fixed loopback host, configurable port, shared token over unencrypted TCP; no code sandbox | Localhost by default; no socket authentication or encryption; optional safe-mode validation, off by default | Configurable host and port; add-on socket requests have no authentication; narrow, explicitly bypassable weak sandbox |
| Blender requirement | 3.6+ declared; 5.3 tested | 3.0+ | 5.1+ at the compared commit |

### Where the alternatives are stronger

- **MCP for Blender** provides turnkey asset libraries, generation services,
  visual inspection tools, and optional safe-mode script validation.
- **Blender Lab MCP** provides bundled API/manual search, structured scene
  inspection, screenshots, render tools, and background `.blend` execution. Its
  background tools launch a separate Blender process, not the live GUI. A dirty
  open file is copied to a temporary file for that process, and deferred responses
  are rejected in background mode.
- **hermes-bridge** fits when the priority is a TD-led interactive pipeline that
  reuses existing conventions and tooling with minimal upstream machinery.

### Studio limits to plan around

Per-user identity, RBAC, approval workflows, immutable audit retention, convention
compatibility checks, and code sandboxing remain outside the bridge. Session
labels and counters are visibility features, not enforcement. A studio needing
those controls must add them around the agent and client path.

The token file is created with mode 600, but loose permissions on an existing file
are reported rather than corrected. Protect the file accordingly. Studio adoption
also needs license review: AGPL-3.0-only is strong copyleft; modified versions supporting remote network interaction have Corresponding Source obligations under section 13.

## Files

- `hermes_bridge.py`: Blender add-on (v0.3.0). Starts a localhost TCP server and
  runs incoming code on Blender's main thread through a `bpy.app.timers` pump.
  The Python namespace persists across requests, so `bpy` and any variables you
  set stick around until the add-on module is reloaded or Blender restarts. Adds:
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

Code execution replies are one JSON object: `{"ok": bool, "stdout": str,
"result": repr or null, "error": traceback or null}`. Set `result = ...` in your
code to return a value. Multi-line code works through a heredoc. Authentication,
protocol, and timeout failures can return shorter objects; see below.

Client settings can also come from the environment: `HERMES_BRIDGE_PORT` for the
port and `HERMES_BRIDGE_CLIENT` for the session label. The flags win over the
environment.

## Protocol

One JSON line in: `{"token": "...", "code": "...", "client": "optional label"}`.
Code execution replies contain `ok`, `stdout`, `result`, and `error`.
Authentication, protocol, and timeout failures may contain only `ok` and `error`.
`client` is optional and only used for the panel's session list. It is a label,
not authentication.

The server waits up to 60s for queued code to finish. A timeout does not cancel
the job: queued code may execute later, and running code may finish after the
client has received the error. Split long jobs and treat a timed-out request's
outcome as unknown.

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

Current repo version: 0.3.0 (`bl_info` and this README agree).

- **Live read-only recheck (Blender 5.3.1, macOS, 2026-12-26):** the installed
  add-on matched repo version 0.3.0. Scene, filepath, module path, version, and
  port readback succeeded; the timer was registered and the panel class present.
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
  bind failure and recovery, client flag, and environment overrides. A 2026-12-26
  recheck also confirmed the short auth/timeout error replies and that a job can
  execute after its request has timed out.
- **Not verified:** undo behavior of bridge-made edits, behavior across Blender
  restarts, the sidebar panel's on-screen drawing in a real Blender UI (its data
  path is live-tested), Blender versions other than 5.3, Windows/Linux.
  `bpy.data.is_dirty` is not a reliable save-state signal: it read False after
  in-memory edits in one session and True after edits in another, cause unknown.

Except for the dated rechecks, these are historical verification notes, not a live
health check. Blender loads its installed copy, which can lag the repo; inspect
the live module's `bl_info` before assuming a feature is present.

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

hermes-bridge is licensed under the GNU Affero General Public License v3.0 only (`AGPL-3.0-only`). See the full text in [`LICENSE`](LICENSE). Copyright (C) 2026 izzy.

This change applies to new distributions. Copies already distributed remain governed by the license terms under which they were received.
