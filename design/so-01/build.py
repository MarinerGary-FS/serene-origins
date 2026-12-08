"""Build the editable SO-01 jar from measurements.json and the supplied label print.

Runs in Blender 4.5+ (`blender -b --python build.py`) or with the `bpy` module
(`python build.py`). Output, all in design/so-01/:
  Serene-Origins-SO-01.blend   editable source, real-world scale (metres), 120-frame turntable
  exports/jar-master.glb       uncompressed glTF master (full-resolution label)
  build/label-wrap.png         label print with the die-cut corner mask in alpha

Every dimension comes from measurements.json. Values marked "estimated" there are
read from the reference video and must be replaced by measured values before the
model is called accurate.
"""
import json
import math
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
MM = 0.001


def load_measurements():
    raw = json.loads((HERE / "measurements.json").read_text())
    m = {k: v["value"] for k, v in raw.items() if not k.startswith("_")}
    if m["body_diameter"] is None:
        m["body_diameter"] = (m["label_width"] + m["label_seam_gap"]) / math.pi
    if m["cap_diameter"] is None:
        m["cap_diameter"] = 0.988 * m["body_diameter"]
    return m, raw


def label_texture(m):
    """Print artwork + rounded die-cut corners in alpha. Artwork pixels are untouched."""
    import numpy as np  # bundled with Blender

    src = bpy.data.images.load(str(HERE / "source/label-print-275x85.jpg"))
    w, h = src.size
    px = np.empty(w * h * 4, dtype=np.float32)
    src.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    r = m["label_corner_radius"] * w / m["label_width"]
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32) + 0.5
    dx = np.maximum(np.maximum(r - xs, xs - (w - r)), 0)
    dy = np.maximum(np.maximum(r - ys, ys - (h - r)), 0)
    px[..., 3] = np.clip(r - np.hypot(dx, dy) + 0.5, 0, 1)
    out = HERE / "build/label-wrap.png"
    out.parent.mkdir(exist_ok=True)
    img = bpy.data.images.new("label-wrap", w, h, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = str(out)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(src)
    return img


def material(name, color, roughness, coat=0.0, coat_roughness=0.1):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    return mat


def empty(name, parent=None, z=0.0):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location.z = z
    return obj


def lathe(name, profile, mat, parent, segments=192, ribs=0, rib_depth=0.0,
          rib_zone=None, start=0.0, arc=math.tau, closed=True):
    """Revolve (radius, z) points in metres. UV u runs around, v runs up the profile."""
    verts, faces = [], []
    cols = segments + 1
    for r, z in profile:
        for i in range(cols):
            a = start + arc * i / segments
            rr = r
            if ribs and rib_zone and rib_zone[0] <= z <= rib_zone[1] and r > 0.002:
                rr = r - rib_depth * (1 - math.cos(a * ribs)) / 2
            verts.append((rr * math.sin(a), -rr * math.cos(a), z))
    for row in range(len(profile) - 1):
        for i in range(segments):
            p = row * cols + i
            faces.append((p, p + 1, p + cols + 1, p + cols))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    uv = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        poly.use_smooth = True
        for li in poly.loop_indices:
            row, col = divmod(mesh.loops[li].vertex_index, cols)
            uv.data[li].uv = (col / segments, row / (len(profile) - 1))
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.data.materials.append(mat)
    return obj


def build():
    m, raw = load_measurements()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    R = m["body_diameter"] / 2 * MM
    Rc = m["cap_diameter"] / 2 * MM
    Rn = m["neck_diameter"] / 2 * MM
    Hb = m["body_height"] * MM
    sh = m["shoulder_drop"] * MM
    nh = m["neck_height"] * MM
    Hc = m["cap_height"] * MM
    br = m["base_radius"] * MM

    plastic = material("SO-01 jar black PET", (0.012, 0.013, 0.013), 0.30, coat=0.15, coat_roughness=0.25)
    cap_mat = material("SO-01 cap black PP ribbed", (0.016, 0.016, 0.016), 0.42)
    wrap = material("SO-01 gloss label", (1, 1, 1), 0.32, coat=1.0, coat_roughness=0.06)
    tex = wrap.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = label_texture(m)
    tex.image.pack()
    bsdf = wrap.node_tree.nodes["Principled BSDF"]
    wrap.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    clip = wrap.node_tree.nodes.new("ShaderNodeMath")  # Round = alpha clip; exports as glTF MASK
    clip.operation = "ROUND"
    wrap.node_tree.links.new(tex.outputs["Alpha"], clip.inputs[0])
    wrap.node_tree.links.new(clip.outputs[0], bsdf.inputs["Alpha"])
    if hasattr(wrap, "surface_render_method"):
        wrap.surface_render_method = "DITHERED"
    if hasattr(wrap, "blend_method"):
        wrap.blend_method = "CLIP"

    jar = empty("Jar pivot")
    shoulder_top = Hb
    neck_base = Hb + 0.0005
    # Body: rounded heel, straight wall, short flat shoulder, neck finish.
    heel = [(R - br + br * math.sin(t), br - br * math.cos(t))
            for t in [i * math.pi / 2 / 6 for i in range(7)]]
    body_profile = [(0.0005, 0.0), (R * 0.82, 0.0)] + heel[1:] + [
        (R, Hb - sh), (R * 0.997, Hb - sh * 0.45), (R * 0.975, Hb - sh * 0.12),
        (R * 0.94, shoulder_top), (Rn + 0.0012, shoulder_top), (Rn, neck_base),
        (Rn, neck_base + nh), (Rn - 0.0025, neck_base + nh), (Rn - 0.0025, Hb - 0.004),
        (0.0005, Hb - 0.004)]
    lathe("Body", body_profile, plastic, jar)

    cap = empty("Cap pivot", jar, Hb - sh * 0.15)
    cap_profile = [(0.0005, 0.0003), (Rc * 0.93, 0.0003), (Rc * 0.985, 0.0012), (Rc, 0.0028),
                   (Rc, Hc - 0.0035), (Rc * 0.992, Hc - 0.0016), (Rc * 0.965, Hc - 0.0003),
                   (Rc * 0.90, Hc), (0.0005, Hc)]
    lathe("Cap", cap_profile, cap_mat, cap, segments=m["cap_rib_count"] * 6,
          ribs=m["cap_rib_count"], rib_depth=m["cap_rib_depth"] * MM,
          rib_zone=(0.0025, Hc - 0.003))

    # Label: exact print length wrapped at the wall radius; the remainder of the
    # circumference is the seam gap. Front of the print (logo) faces -Y.
    Rl = R + 0.00015
    arc = m["label_width"] * MM / Rl
    z0 = m["label_bottom_offset"] * MM
    z1 = z0 + m["label_height"] * MM
    logo_u = 0.30  # logo panel centre sits ~30% across the print
    lathe("Label", [(Rl, z0), (Rl, z1)], wrap, jar, segments=256,
          start=-arc * logo_u, arc=arc)

    # Turntable: one clockwise revolution, 120 frames at 24 fps (5 s), linear.
    scene.frame_start, scene.frame_end = 1, 120
    scene.render.fps = 24
    prefs = bpy.context.preferences.edit
    prefs.keyframe_new_interpolation_type = "LINEAR"
    jar.rotation_euler.z = 0
    jar.keyframe_insert("rotation_euler", index=2, frame=1)
    jar.rotation_euler.z = -math.tau
    jar.keyframe_insert("rotation_euler", index=2, frame=121)
    scene.frame_set(1)

    scene["so01_measurements"] = json.dumps(raw)
    total = Hb - sh * 0.15 + Hc
    print(f"SO-01 build: diameter {m['body_diameter']:.1f} mm, overall height {total / MM:.1f} mm, "
          f"label arc {math.degrees(arc):.1f} deg, seam {m['label_seam_gap']:.1f} mm")

    (HERE / "exports").mkdir(exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(HERE / "exports/jar-master.glb"), export_format="GLB",
                              export_animations=False, export_yup=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE / "Serene-Origins-SO-01.blend"), compress=True)


if __name__ == "__main__":
    build()
