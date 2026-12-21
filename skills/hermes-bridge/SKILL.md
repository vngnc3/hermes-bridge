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
5. **Read originals in the same call, before the first write,** and return them in `result`. Don't rebuild originals from an earlier call: a sweep or a previous script may have changed them, and the readback then reports the changed value as the original.
6. **Call `bpy.context.view_layer.update()` after any move** before reading `matrix_world`, bounding boxes, or projecting points. Without it the same script reads the old pose and a move looks like it did nothing.
7. **Verify the count you asked for.** `ok: true` alone isn't proof.
8. **Report every change** so the owner can Ctrl+Z.

## Rules

- Never save (`save_mainfile` or any other save) unless the owner explicitly asks.
- Don't install, enable, upgrade, or replace Blender or add-ons without an explicit request.
- Don't delete or hide hero objects without confirming with the owner.
- If the connection is refused, the add-on is off, Blender is closed, or the port is wrong. Ask the owner. Don't launch Blender yourself.
- If the port is in use (`Address already in use`), tell the owner. Don't pick another port or kill processes.
- Don't infer why `bpy.data.is_dirty` changed. It read False after in-memory material edits in one session and True after geometry edits in another. Say the cause is unknown, and ask the owner whether they saved.

## Pitfalls (Blender API)

- Operator kwargs and input names change between versions. Check the signature in the traceback instead of guessing. Read `bsdf.inputs.keys()` before touching a Principled BSDF.
- Bounding boxes are local space. Transform with `matrix_world` before world placement.
- Raycasts: `obj.evaluated_get(depsgraph).ray_cast`, with origin and direction in local space (`matrix_world.inverted()`). Start above the surface and cast down.
- Object scale changes surface height. Place from the ray hit, not a fixed z.
- Share one mesh across instances (`bpy.data.objects.new(name, mesh)`). Don't copy per instance.
- Node sockets: select by `identifier`, not name, for Mix nodes. Print `[(s.identifier, s.name) for s in node.inputs]` before linking to an untouched node.
- `links.new` doesn't dedupe. Check `nt.links` for an existing from/to pair first.
- Principled BSDF on 5.3: `Specular IOR Level` exists and `Specular` doesn't. Other inputs confirmed in the same probe: `Base Color`, `Metallic`, `Roughness`, `Emission Color`, `Emission Strength`, `Coat Weight`, `Transmission Weight`.
- A thin plate on a sloped surface must match the slope's tilt. Changing the housing height changes the slope too. A plate kept at 8.3 degrees on a slope that had become 7.7 degrees read 16.24 mm at its top corner against a 15.5 mm housing. Recompute the tilt from the current geometry (`atan(rise / run)`), then check all eight corners against the spec height. Keep the plate's far end on the slope too.
- Coplanar faces z-fight. Raise a marker 0.1 mm above the face rather than sinking it below. A sunk marker is hidden in the render, and a readback that looks fine won't show that.
- Geometry Nodes modifier inputs on 5.3: `md['Input_1'] = x` raises `TypeError`, `md.inputs` doesn't exist, and `md.properties` isn't iterable. Use `md.properties.inputs.<identifier>.value` (identifiers come from the group-input node's output sockets). After `modifiers.remove(md)`, don't touch `md` again — even `md.name` raises `ReferenceError`; capture the name first.
- `bpy.data.objects.new(name, None)` returns an EMPTY. Assigning a Mesh to it later raises `TypeError`. Create the mesh first and pass it in, or remove the object and its old mesh datablock and build both fresh.
- `display_device` sits on `scene.display_settings`, not `scene.view_settings`. One `AttributeError` in a batched probe discards the whole result.

## Modeling checks

1. **Preflight the envelope.** Compute the planned sizes from the spec as plain numbers and assert them before the first mutation. A readback after the build is too late.
2. **Name every rebuild by prefix.** Delete everything with the prefix, rebuild the full set, and read back the removed count and the rebuilt count. Cameras that share the prefix count too.
3. **One material per role, checked.** Fetch-or-create each role material, clear its node tree, then assign. Read back that every object has exactly one material and that objects outside the build are untouched.
4. **Tag provenance.** Set `obj["provenance"]` to `spec`, `photo`, or `guess` on each object you create, and add a `source` note when it's not a spec. Guessed dimensions are otherwise indistinguishable from measured ones.
5. **Blockout visibility.** Set `shading.color_type = 'RANDOM'` for a Workbench preview so parts sharing a normal can be told apart. Restore it in the `finally`.
6. **Support footprint, not bbox centre, for stacked pieces.** Check a piece that sits on another (a bust on a socle, a socle on a plinth) in world space: take the world verts within ~2 cm of the piece's lowest z and compare their x/y range with the support's top face. A non-symmetric mesh has its base centre off the bbox centre, and a bbox overstates a rounded base. `base_footprint` in `templates/blockout_helpers.py` does this; call `view_layer.update()` first.
7. **Don't remove islands by size.** A multi-part mesh (a pipe run is body + one island per flange + bolts) is many disjoint islands, and "keep the largest island" deletes the body. Match islands by location/bounds, or rebuild the whole named object from its known layout.
8. **Rebuilds recreate every object they delete.** Check the count per collection, not one total: a cleanup that removes a subset and a rebuild that covers part of it leaves the scene missing pieces a total can hide.

## Lookdev, framing, and node graphs

`references/lookdev-and-framing.md` has the projection check, a world-graph trace, the Mix socket identifiers (5.3), multiply-not-lerp for darkening, and the object-replacement and optimizer rules. Read it before framing a camera, changing a world or look, or linking a Mix node.

- `references/surface-shading.md`: dark glass, metal cladding, grime masks, and how to verify a reflection with pixel probes and a stripe-world test instead of trusting the vision model.
- `references/architecture-modeling.md`: massing, boolean-cut recesses, signage, rebuild cascades, and envelope checks against a hard bounding box. Helpers in `templates/facade_helpers.py`.
- `references/textured-materials.md`: CC0 texture sets (ambientCG) into a Principled node tree, colour spaces, and licence tagging. `templates/blockout_helpers.py` has the box/aim/footprint/camera-snapshot helpers those notes use.

## Test renders (for looks)

1. Render with `write_still=True` to a scratch PNG. Don't read `Render Result` from the bridge. Its pixels come back empty.
2. Load it with `bpy.data.images.load(path, check_existing=False)`.
3. Blender rows are bottom-up. Row 0 is the bottom of the frame.
4. Save these first: engine, resolution x/y/percentage, samples, camera, file format, `filepath`, and any shading mode you change. Restore all of them in a `finally`. Read them back and compare to the saved values. Remove the loaded image.
5. Pixel numbers alone don't prove direction. Pair them with a visual check, and keep the visual check to yes/no questions. It doesn't measure. When the visual check alleges a lighting problem, confirm with pixel values or a single-variable probe (a pure red world, a 96x96 render read back in PNG) before touching lights or materials. It has misread ordinary daylight as flat and called a face-on dark pane a void.
6. A world gradient needs Texture Coordinate `Generated`; feeding `Normal` a constant renders a flat grey sky. Check any world or sky change with a 96x96 probe render and a pixel readback along the frame.
7. Cap Cycles preview renders at two views per bridge call (e.g. 840x1050, 24-28 samples, denoise). Three or four in one call can exceed the 60s timeout while Blender keeps rendering in the background, leaving follow-up calls timing out too.
8. If a temporary camera is deleted after a preview, `scene.camera` can be left as `None`. Restore the saved camera by name and read `scene.camera.name` back in the final check.
