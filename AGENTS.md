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

## Skills

Agent-specific skill files live in `skills/`. A harness that supports skills can load
`skills/hermes-bridge/SKILL.md`. Harnesses that don't can read it as plain
instructions.
