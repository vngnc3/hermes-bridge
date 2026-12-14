# architecture modeling: blockout to production against a hard envelope

Use when the scene carries a user-placed bounding box and the task is to model a real building inside it. Helpers referenced here are in `templates/facade_helpers.py`; the helpers ran on a live Blender 5.3 session.

## 1. The envelope is the law

- Read the envelope object's world-space corners (`matrix_world @ bound_box`) and any scale figure before touching geometry. The box may not be axis-aligned to the axes a spec sheet uses; trust the box.
- A spec sheet (generated or otherwise) is reference only: its axis convention may be Y-up, its dimensions may disagree with its own vertices (a stated 14° flare whose footprint verts give 15.9°), and a stated yaw may be absent from the scene. The user's box and reference photos outrank the sheet.
- Map the sheet once, in code: e.g. (Xs, Ys, Zs) -> (Xb, Yb, Zb) = (Zs, -Xs, Ys), with the sign chosen so the building front faces the scale figure. Verify two known points before modeling.
- Put the model reference object in WIRE display and leave its `hide_render` as found (or report the toggle if you hide it to preview).

## 2. Massing

- Tower: one lathe profile, bottom-up (r, z) rings, stepping radius at zone boundaries (recessed ground drum, stepped crown). Keep it one object with per-band face material indices instead of stacked objects.
- Wing: extruded trapezoid from footprint verts; band trims are slab prisms from `offset_poly`, boolean-cut where an opening crosses them.
- Leave margin: every proud element (band, parapet, rim, sign) eats into the envelope margin. Compute the miter overshoot before choosing the base footprint (see pitfalls in SKILL.md).

## 3. Recessed bays (atrium, curtain walls, entrance voids)

- Build the cutter in wall space (u along the wall, o along the outward normal, z), boolean DIFFERENCE with solver EXACT, apply through `bpy.data.meshes.new_from_object(evaluated)` — no operator context needed.
- After the cut, assign the pocket faces a darker material by projecting each polygon centre back into (u, o, z) and testing the pocket bounds. The outer wall face sits at o = 0 and must not match.
- Cut the proud band slabs with the same cutter so horizontal bands terminate at the opening instead of crossing it.
- Inside the pocket: glass plate near the back, mullion grid proud of it, chunky beams proud of the wall plane, billboards aligned to mullion u-positions with bezel frames, small brackets behind panels if the viewing angle exposes the gap.
- A boolean pocket on a solid reads shallow from a distance; depth cues are the patterned reveal, the beam shadows and a brighter mullion material, not the cut depth alone.

## 4. Signage

- A flat sign near a cylinder's tangent is swallowed at its centre: the surface sits `r - sqrt(r² - x²)` above the tangent plane at half-width x. Either fit the panel to the chord or step the crown radius in (0.3 m on a 6.5 m tower cleared a 7 m sign) and mount the sign at the envelope limit.
- Keep lettering as FONT curve objects so the owner can edit the copy. Extrude for depth, rotate X 90° to face -Y, then set the front face from the measured world bbox after every body/size change; recentre x from the bbox too.
- `align_x='CENTER'` still lands off-centre on numerals — recentre from the measured world bbox (`place_flat` in `templates/facade_helpers.py`).
- Subtext (a brand line under the numerals) needs `space_character` and its own bbox pass; it always looks smaller in the reference than the numbers suggest.

## 5. Rebuild cascade

- Every piece derived from a wall frame (glazing strips, atrium plates, mullions, billboards, wall-mounted letters) is bound to that frame. Change the footprint and the wall moves; pieces built from the old frame float by the delta.
- Derive wall frames from the current polygon in the same script and rebuild the entire dependent set together. Material slots die with the mesh on rebuild — reassign slots and per-face indices in the same pass.
- When the envelope check fails after a trim pass, prefer insetting the base mass and rebuilding the dependent set over shaving trims one by one.

## 6. Verification loop (every pass)

1. Envelope check: world bbox per object vs the box (`envelope_check` in `templates/facade_helpers.py`).
2. One binary probe for whatever changed: sky-only 96×96 render for world/light, a pure red world for "is the background driven", pixel readback along the frame for gradient direction.
3. Luminance stats (p10 / median / p90) for contrast; a 0.45–0.58 band with p90 near 0.58 means the frame reads flat no matter what the vision model says.
4. Vision check for character/composition only; it misreads daylight as "flat, no sun" and invents detail. Downscale the PNG (`sips -Z 960`) if the call times out.
5. Framing: project known world points with `world_to_camera_view`; never fit against eyeballed 2D landmarks.

## 7. Detailing pass after the massing is signed off

- Bevel every hard-surface solid, add sills under glazing bands, a stone plinth at the base, standoff posts behind crown signs — then re-run the envelope check. A boolean-cut body can land ~1 mm below z=0 from float error; ignore it if the rest is in.
- Recipes for glass, cladding, grime and reflection verification are in `references/surface-shading.md`.
