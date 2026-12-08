# SO-01 asset manifest

Original uploads are held on external storage outside the deployment directory. Relative paths resolve from the repository root. Serene Origins supplied the reference material. No redistribution license was supplied. Three.js 0.180.0 is bundled under its included MIT license.

| File path | Bytes | SHA-256 | Provenance |
| --- | ---: | --- | --- |
| `/Volumes/Garys External/Development/serene-origins/so-01-references/Serene Origins Jar.mp4` | 1,845,129 | `d1230d82dabafdaa837a7d3ae737576dbc13774ff9b22f302a7118f3244422b8` | Uploaded in Create jar design mockup. Primary physical reference. |
| `/Volumes/Garys External/Development/serene-origins/so-01-references/Serene-Origins-Label-275x85mm (1).pdf` | 1,460,326 | `9ecc5d024a6db47ce541aec3f8e7913668e95d68282e88d75cfe6fdcbd8cb1bb` | Uploaded in Create jar design mockup. One 275 × 85 mm flat artwork page. |
| `public/ingredient-preview/assets/jar-video.mp4` | 1,013,145 | `e30d94f6cf78b17c4a30dd3773a8dd1008f1880178c1fc8cb4faea3a3d3383da` | Production derivative. Byte-for-byte match with public asset. |
| `public/ingredient-preview/assets/jar-front.webp` | 226,546 | `859a0b0a02ce3d48a759db97334538a2a99dfadff1e5ae0068251492acbec42e` | Production gallery. Byte-for-byte match with public asset. |
| `public/ingredient-preview/assets/jar-back.webp` | 176,042 | `56a547bb25f7706c7404e4d798a5f035fa437967a88036362528759a4c237f22` | Production gallery. Byte-for-byte match with public asset. |
| `public/ingredient-preview/assets/official-logo.svg` | 142,932 | `a8ac192b264d0714de8846d88442f4652b070bc802469be2df791a6f25c01651` | Production logo. Byte-for-byte match with public asset. |
| `public/ingredient-preview/assets/botanicals.webp` | 228,816 | `0a12b51eaa2480a559cd836ec84f780765ebb16c54a364249d8fd0edf3de0583` | Existing production botanical group used in chapter two. |
| `public/ingredient-preview/assets/nutrients.webp` | 98,710 | `2a5c92fcc4ad922337d80d1c2eae0fc5b5bb49a906d129fe99f1c6d88a65b463` | Existing production nutrient group used in chapter two. |
| `design/so-01/source/label-print-275x85.jpg` | 1,146,954 | `cbc52b6873b43f983ac65032cf8c7700c1f540c4dc677b3b66aeff200c0a07a3` | The PDF's embedded image, extracted unchanged with `pdfimages -j` (2404 × 743 px, 222 ppi). Replaces the earlier re-rasterised `label.png`. Packed into the Blend. |
| `public/ingredient-preview/preview/product-experience/jar.glb` | 1,796,816 | `a4eb1ea8c029eef8a768c5cfe413145f25cdfe2951e46554c852a47a7c01a696` | Generated from the editable Blender geometry and PDF texture. |
| `public/ingredient-preview/preview/product-experience/poster.webp` | 34,652 | `d44515a66a9fe89ce94c8a5d668a6d7098f19195b5af0a6f5fe3bfd8acedb3a1` | Generated from the Blender front still. |

| `/Volumes/Garys External/Development/serene-origins/so-01-references/Serene-Origins-Approval-v4.jpg` | 521,240 | `af9962c6f3608bdfbadc98b8b067e85a31974f1084518c2ae10537ae7bccc921` | Materialized from the authenticated Library preview. Packaging concept. |
| `/Volumes/Garys External/Development/serene-origins/so-01-references/Serene_Origins_90_Second_Commercial_Production_Brief.pdf` | 414,009 | `85596dfc8faefa4834176b020d2c823ee872cd9157c60fa41376fe04cbf5a4f9` | Uploaded in Compare Video Plans. Campaign line and production visual direction. |

## v2 rebuild (Dec 2026)

Dimensions are derived from the confirmed 275 × 85 mm label and proportions read from the jar video, not measured: body diameter = (275 mm + ~10 mm seam gap) / π ≈ 90.7 mm, and the 85 mm label height scales the body and cap. The jar is driven by `measurements.json`; see `README.md` for the pipeline and the source of every value. The section below is the original Codex note, kept for history.

## Pending owner review (v1)

- The original physical video governs relative dimensions, straight sidewall, seam gap, black cap ribbing and moving highlights. The printed artwork width and height alone do not establish the jar diameter, the wrap gap or overall dimensions. The editable profile uses approximate proportions derived from the footage.
- The recovered uploaded label PDF includes the front art and ingredient panel. No production lot or expiry value appears in the model. The physical video shows marking beneath the panel. Final print-master status, exact rib count, dimensions and production ink placement remain unconfirmed.
- The exact Library originals for generated 275 × 85 label JPG, transparent cutout, botanical trio PNG, four nutrient studies PNG, botanical supplement jar PNG, and matte black ingredient panel PNG were not recovered. The second PDF was linked in chat history but its generated sandbox file was not materialized. No supplier dimension drawing or preexisting editable model was located. Existing production botanical and nutrient derivatives were used in the preview.

## Build and rollback

- Run Blender 4.5 in background with `--python design/so-01/build.py` to regenerate the GLB and stills from the packed source inputs. The editable Blend has a 72-frame turntable timeline. It can be rendered at any output size.
- Bundle `design/so-01/scene-source.js` with pinned Three.js 0.180.0 and esbuild 0.25.12 using `esbuild --bundle --minify --format=esm --legal-comments=eof`. Output to the preview directory as `scene.js`.
- The branch adds an isolated static route and one Vercel rewrite. To remove the prototype, revert the branch commit or remove the preview deployment. The production alias needs no rollback.
