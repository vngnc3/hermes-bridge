# surface shading: glass, cladding, grime, and reflection verification

Use when a modeled asset has to read as real material from a ground-level camera, or when a render check calls glass/metal "flat" and you need to know whether the shader or the test environment is at fault. Values come from live Blender 5.3 work through the bridge.

## Dark architectural glass

- Principled BSDF: `Metallic 0.0`, `Base Color` near black (0.008–0.02), `Roughness` 0.02–0.06, `Coat Weight 1.0`, `Coat Roughness` ~0.02, `IOR` 1.5. Fresnel plus the coat do the reflection. A metallic term with a near-black base multiplies the reflection by black, so the pane reads matte.
- Face-on, a dark pane is correctly dark (0.09–0.17 sRGB in a bright daylight scene); at grazing angles the same pane mirrors the environment hard (~0.7–0.8 in the same frame). Judge glass from a grazing view only.
- Waviness (roller wave): two chained Bump nodes driven by object-space Noise Textures — coarse (scale 0.4–0.6, strength ~0.3, distance ~0.10) plus fine (scale ~1.7, strength ~0.1, distance ~0.02). Coarse bump normal -> fine bump normal -> Principled `Normal`. Keep both in object space so adjacent panes share the wave field.
- Roughness variation: a second noise -> Map Range 0.015–0.06 into `Roughness`.
- Positioning: put the glass plane close behind the facade plane (0.3–1.0 m in a recess). Glass sunk 1.8 m into a pocket collects almost no reflections at street angles and reads as a black void.

## Metal cladding

- Metallic 0.9, base 0.52–0.63, roughness driven by a noise ramp ~0.15–0.45.
- Panel seams as modulo masks in object space (period ~0.9 m in z for courses; ~1.9 m in x/y for vertical joints) -> LESS_THAN width 0.03–0.04 -> SUBTRACT from 1 -> Bump strength ~0.8, distance ~0.045.
- Vertical joints from an x/y grid only work on flat walls; on a cylinder they draw two fixed-azimuth stripes. Cylinders get horizontal courses only.

## Grime and weathering (what reads at ground level)

- Vertical streaks: Mapping scale (2.2, 2.2, 0.12) on object coords -> Noise -> Map Range 0.30–0.55 clamped to a 0–0.55 mask.
- Dirt rising from the base: Separate XYZ Z -> Map Range 0–7 m to 0.55–0, clamped. MAXIMUM() the two masks, then Mix (RGBA; select sockets by identifier `Factor_Float` / `A_Color` / `B_Color` / `Result_Color`) toward base × 0.55.
- Concrete: the same streak mask drives albedo 0.33 -> 0.20 and a bump (strength 0.3, distance 0.02).
- Stone plinth under a glazed base band: base 0.055, roughness noise 0.5–0.7.
- Printed banners: roughness 0.5–0.55. Lower roughness gives a hard white sun streak across the print.

## Verifying reflections (numbers before shader edits)

1. Project known world points on the pane with `world_to_camera_view` and sample the saved PNG at those pixels via `bpy.data.images.load` + `.pixels`. Compare face-on vs grazing. A 4–8× brightness ratio is correct Fresnel; a uniform dark result everywhere is a shader or environment problem.
2. Stripe-world test: temporarily replace the world with a Wave Texture (bands, scale ~6, `bands_direction='Z'`) through a black/white ColorRamp into Background, and render the pane at 960×540. Straight stripes = the shader ignores detail; wavy stripes = the waviness works. Restore the sky afterwards.
3. A smooth gradient sky gives a mirror nothing to distort. For look checks, add a temporary `context` collection of plain grey massing blocks around the asset so reflections carry structure and edges — then delete the collection, its objects, its meshes and its materials before reporting. Reflections without context are unfalsifiable.
4. The vision model rates the whole frame and will call dark glass an "opaque void" at any angle. Trust projected-pixel probes over its prose, and treat "too flat / too dark" as a cue to probe, not a verdict.

## Detailing pass that pays at render scale

- Bevels on every hard-surface solid: body / structural beams 0.03; trims, frames, rims 0.01–0.015; glazing strips 0.006; 2 segments, 35° angle limit. Apply through the evaluated-mesh swap (`new_from_object` after adding the modifier, then swap `ob.data` and remove the modifier) — no operator context needed.
- Sills under each glazing band (dark metal, ~0.12 m tall, 6–8 cm proud), a stone plinth band around the base, standoff posts behind flat crown signs sized off the surface radius (`y_surface = cy - sqrt(r² - x²)`).
- After the pass, re-run the envelope check and confirm the material slots survived the mesh swap (they do when the swap only replaces `ob.data`).
- Fine seams and grain belong in material bump (a modulo-mask to bump chain in object space), not geometry. Spend polys on silhouette and the few hero features.
- Procedural ad panels read as placeholders by design: say so in the report and name the swap path (image texture plus UVs) for when real art arrives.
