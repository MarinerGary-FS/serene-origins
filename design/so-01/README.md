# SO-01 jar: source, pipeline and status

Everything here regenerates from three inputs: `measurements.json`, `source/label-print-275x85.jpg`
and `lighting.json`. Change a measurement, re-run, and every render and the web model follow.

| Step | Command | Output |
| --- | --- | --- |
| Build | `blender -b --python build.py` (Blender 4.5+) or `python build.py` with the `bpy` wheel | `Serene-Origins-SO-01.blend` (editable, metres, 120-frame turntable), `exports/jar-master.glb`, `build/label-wrap.png` |
| Web model | `./optimize.sh` | `exports/jar-web.glb` (meshopt + 2048 px WebP label, ~215 KB) |
| Approval stills | `python render.py stills --height 1500 --out renders/approval` | front, back, side (seam), three-quarter; each as `.png` on backdrop and `-transparent.png` |
| 4K marketing stills | `python render.py stills --height 3840 --samples 256 --out exports/4k` | 3072 x 3840 versions of the same views |
| Campaign look | add `--rig brand-forest` | forest green ground, gold rim lights (commercial brief) |
| Turntables | `python render.py turntable --format 16x9` (also `1x1`, `9x16`; `--height 2160` for 4K) | PNG frame sequence, then `ffmpeg -framerate 24 -i %04d.png -c:v libx264 -crf 16 -pix_fmt yuv420p out.mp4` |

`build/` and `exports/` are generated. Frame sequences and 4K exports are kept out of git.

## Source of each fact

- **Label artwork**: `source/label-print-275x85.jpg` is the raster embedded in
  `Serene-Origins-Label-275x85mm (1).pdf` (2404 x 743 px, 222 ppi, extracted byte-for-byte with
  `pdfimages -j`; SHA-256 `cbc52b68…a07a3`). The PDF page is exactly this one image, so it is the
  highest-fidelity source available. The previous `label.png` was a re-rasterisation and is replaced.
- **The PDF is the confirmed finished label** (owner confirmation, 8 Dec 2026, from the finished jar shown in the video and photos). Checked against `Serene Origins Jar.mp4`: same panel
  order (botanical, logo, botanical, ingredients, botanical), same type, same amounts, and the plain
  black end margins of the PDF are the blank zones either side of the seam on the jar. The physical
  label also has rounded die-cut corners (modelled as an alpha mask; artwork pixels unchanged).
- **Not in the PDF**: the batch number and best-before date are printed on the jar after labelling
  (visible under the ingredients panel in the video). They are deliberately left off the model.
- **Dimensions**: see `measurements.json`. Each value is marked `artwork`, `derived`, `estimated` or
  `measured`. Today nothing is `measured` and no measurements are expected soon; the estimated values are the working geometry. Visual approval of the jar is not dimensional verification. The body diameter (90.7 mm) is derived from the label length
  plus a 10 mm seam gap estimated from the video, so it is a working value only.

## Ingredient amounts (from the label artwork, per serving)

Lysine 2,000 mg · Olive Leaf Extract 500 mg · Reishi Mushroom Extract 500 mg · Astragalus Extract 500 mg ·
Zinc 15 mg · Vitamin D3 25 mcg (1,000 IU) · Selenium 55 mcg. These match the commercial brief.
