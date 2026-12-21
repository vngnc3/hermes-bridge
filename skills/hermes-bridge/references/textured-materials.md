# textured materials (CC0 sets)

Use when a blockout needs a real surface texture rather than a flat placeholder colour. Worked with ambientCG sets on Blender 5.3.

1. Search for the set and open its asset page. Read the licence and record the source name and licence as a custom property on the material (`mat["license"] = ...`, `mat["source"] = ...`), so a later public-release pass can filter it.
2. Download the 1K JPG package for blockouts: `curl -fL -o <ID>_1K-JPG.zip "https://ambientcg.com/get?file=<ID>_1K-JPG.zip"`, then unzip into a scratch dir (outside the repo and outside the project). The asset page reports the real-world tile size (carpet 016 is about 1.7 m).
3. In the material's node tree, keep only the Principled BSDF and Material Output. Wire `TexCoord (Object) -> Mapping (Scale = 1 / tile_m) -> Image Texture` for each map.
4. Colour map: sRGB. Roughness, AO and normal maps: Non-Color. For normals use `NormalGL` with a Normal Map node (Strength about 0.6) into the BSDF Normal input.
5. Load images with `check_existing=True`, so a re-run reuses them and does not stack duplicate datablocks.
6. A stock albedo is not the final tint. Set the base colour (or a multiply) to match the mood the ask asked for, and verify it in a test render before reporting.
7. If you generate a texture image from Python, build an `array('f')` buffer, call `img.pixels.foreach_set(buf)`, `img.update()`, set `filepath_raw` and `file_format='PNG'`, `img.save()`, then reload the saved file fresh with `check_existing=False` and assert nonzero pixels. A blank 1024x128 PNG is still a few KB and passes a file-existence check.

Licence note: CC0 sets still need the source recorded. Check each asset page — the licence differs per file even on the same site.
