# lookdev, framing, and node graphs (bridge)

Use with `SKILL.md`. These are general Blender lessons from blockout and lighting work through the bridge. Snippets marked "verified" ran read-only on a live Blender 5.3.0 scene. Items marked "prior session" came from earlier notes and were not re-run.

## Camera framing

- Check framing with numbers, not vision. Project points through the camera (verified):

```python
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

s = bpy.context.scene
cam = s.camera
q = world_to_camera_view(s, cam, Vector((x, y, z)))   # world metres
in_frame = 0 <= q.x <= 1 and 0 <= q.y <= 1 and q.z > 0
```

- `x` and `y` are normalized, origin bottom-left. `depth <= 0` means the point is behind the lens, and its x/y mean nothing.
- Project all eight corners of the subject's bounding box through `matrix_world` (not the local `bound_box`), then check the min and max of x and y. A corner is enough to catch a clipped edge.
- Don't fit a camera pose with an optimizer from eyeballed 2D points. The fit doesn't converge on hand-read coordinates (prior session).
- Lens choice (prior session): a steep, close, wide view reads around 18 to 24 mm, a flatter one around 35 mm or more. Changing the lens rescales every projection, so re-run the check.
- Orthographic cameras: for a portrait subject, set `cam.data.sensor_fit = 'VERTICAL'` and size `ortho_scale` to the longer axis plus margin. In one blockout, a 240 mm depth needed `ortho_scale` 0.30 to land at about 0.8 of frame height (verified).

## Node graphs

Trace the chain upstream from the output before editing anything. The visible colour often comes from a branch you didn't expect (verified):

```python
def sval(s):
    try:
        v = s.default_value
        return tuple(round(c, 3) for c in v) if hasattr(v, "__len__") else round(v, 3)
    except Exception:
        return None

def trace(node, depth=0, seen=None, out=None, max_depth=6):
    seen = set() if seen is None else seen
    out = [] if out is None else out
    if node.name in seen or depth > max_depth:
        return out
    seen.add(node.name)
    out.append("  " * depth + f"{node.name} [{node.bl_idname}]")
    for s in node.inputs:
        if s.is_linked:
            for l in s.links:
                out.append("  " * depth + f"  .{s.identifier} <- {l.from_socket.identifier}")
                trace(l.from_node, depth + 1, seen, out, max_depth)
        elif s.enabled and sval(s) is not None:
            out.append("  " * depth + f"  .{s.identifier} = {sval(s)}")
    return out

world = bpy.context.scene.world
out_node = [n for n in world.node_tree.nodes if n.bl_idname == "ShaderNodeOutputWorld"][0]
result = trace(out_node)
```

Unlinked values in the trace are what the graph actually uses. Compare them with your notes before you edit.

## Mix node sockets (Blender 5.3, verified)

Select sockets by `identifier`. Names repeat across float and colour sockets, and a name lookup can hit the wrong one.

- inputs: `Factor_Float`, `A_Float`, `B_Float`, `A_Color`, `B_Color`
- outputs: `Result_Float`, `Result_Vector`, `Result_Color`, `Result_Rotation`
- pick one: `[s for s in node.outputs if s.identifier == "Result_Color"][0]`
- `ShaderNodeMapRange` also carries `*_FLOAT3` sockets; pick `Value`, `From Min`, `From Max`, `To Min`, `To Max`, and `Result` by `identifier`. `ShaderNodeMath` exposes `Value`, `Value_001`, and `Value_002`; two-input ops ignore `Value_002`.
- Mix (RGBA) computes `Result = A*(1-Factor) + B*Factor`: `A_Color` is the Factor=0 branch. If a link swap makes no difference in an ablation render, the link is on the unread branch.

## Look and lighting

- To darken a gradient, multiply it into the image. Don't lerp toward black. A lerp reads as a vignette, while a multiply keeps the texture (prior session, from a vision check on a sky gradient).
- When a request says "sunset" or "night", confirm the visible world colour with a test render before you edit. The graph can read as night while the sun is still warm, or the reverse (prior session).
- Make look changes in world nodes and lights. Don't add a compositor pass unless the owner asks (prior session).
- Judge the look at low res and low samples first, for direction and placement. Judge the final look at final settings, and leave the viewport look to the owner.

## Replacing or reshaping an object

- To replace an object, duplicate its mesh and hide the source (`hide_render` and `hide_viewport`). Don't delete the source. Report both names so the owner can restore it.
- Deform modifiers (Simple Deform, Displace, noise) only bend the existing mesh. They can't add branch structure or thin a dense mass. For a silhouette change, rebuild the geometry instead of stacking modifiers (prior session).
- A dense asset-library tree reads as a solid mass at render scale. Test-render before adding a second modifier.
- Confirm with the owner before you delete or hide anything that matters visually.

## Transform sweeps and optimizers

- Record each object's `matrix_basis` once, before the first change. Set each trial pose as `base @ trial`, never as a cumulative delta, because incremental moves accumulate error with no clean way back (prior session).
- Check candidate validity before you pick a winner. If every candidate hits the penalty ceiling, the "best" is noise. A sweep that returns the same error for every angle hasn't searched anything.

## Probing unfamiliar properties

- Read unfamiliar render or Cycles properties with `getattr(obj, name, '<n/a>')`. One missing attribute raises `AttributeError` and throws away the whole batched read (prior session).
- Operator kwargs are version-sensitive. When a call fails, read the operator signature from the traceback instead of guessing another name.
