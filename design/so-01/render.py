"""Render SO-01 stills and turntables from Serene-Origins-SO-01.blend.

Usage (bpy module or `blender -b --python render.py -- ...`):
  python render.py stills   --rig studio-soft --height 1500 --out renders/approval
  python render.py stills   --rig studio-soft --height 3840 --out exports/4k          # marketing 4K
  python render.py turntable --rig studio-soft --format 16x9 --out exports/turntable  # 16x9, 1x1, 9x16

Every still is written twice: <view>-transparent.png (alpha, with contact shadow)
and <view>.png composited on the rig's backdrop. Turntable frames go to
<out>/<format>/####.png; encode with ffmpeg (see README in this folder).
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
LOGO_U, BACK_U = 0.30, 0.74  # positions across the 275 mm print (logo panel, ingredients panel)


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["stills", "turntable"])
    p.add_argument("--rig", default="studio-soft")
    p.add_argument("--height", type=int, default=1500)
    p.add_argument("--format", default="16x9")
    p.add_argument("--frames", type=int, default=120)
    p.add_argument("--samples", type=int, default=96)
    p.add_argument("--out", default="renders/approval")
    p.add_argument("--views", default="front,back,side,three-quarter")
    return p.parse_args(argv)


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def setup(rig_name, samples):
    bpy.ops.wm.open_mainfile(filepath=str(HERE / "Serene-Origins-SO-01.blend"))
    scene = bpy.context.scene
    m = {k: v["value"] for k, v in json.loads(scene["so01_measurements"]).items() if not k.startswith("_")}
    if m["body_diameter"] is None:
        m["body_diameter"] = (m["label_width"] + m["label_seam_gap"]) / math.pi
    jar = bpy.data.objects["Jar pivot"]
    body = bpy.data.objects["Body"]
    zs = [(body.matrix_world @ v.co).z for v in body.data.vertices]
    cap = bpy.data.objects["Cap"]
    zs += [(cap.matrix_world @ v.co).z for v in cap.data.vertices]
    top, mid = max(zs), max(zs) / 2

    rig = json.loads((HERE / "lighting.json").read_text())[rig_name]
    world = bpy.data.worlds.new("SO-01 world")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*rig["world"]["color"], 1)
    bg.inputs["Strength"].default_value = rig["world"]["strength"]
    scene.world = world
    for spec in rig["lights"]:
        data = bpy.data.lights.new(spec["name"], "AREA")
        data.shape = "RECTANGLE"
        data.size, data.size_y = spec["size"]
        data.energy = spec["power"]
        data.color = spec["color"]
        light = bpy.data.objects.new(spec["name"], data)
        scene.collection.objects.link(light)
        light.location = spec["location"]
        aim(light, (0, 0, mid * 0.9))

    # Shadow catcher floor: gives a soft contact shadow in the transparent renders.
    bpy.ops.mesh.primitive_plane_add(size=2, location=(0, 0, 0))
    bpy.context.object.is_shadow_catcher = True

    cam_data = bpy.data.cameras.new("SO-01 camera")
    cam_data.lens = 85
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = 24
    cam = bpy.data.objects.new("SO-01 camera", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_percentage = 100
    return scene, jar, cam, m, top, rig


def frame_camera(cam, top, aspect, elevation_deg=8.0, fill=0.80):
    """Place the camera so the jar's height fills `fill` of the frame (or width on tall frames)."""
    lens_h = 24.0
    half_fov = math.atan(lens_h / 2 / cam.data.lens)
    subject = top / fill if aspect <= 1.25 else top / 0.72
    dist = subject / 2 / math.tan(half_fov)
    if aspect < 0.7:  # 9:16 - keep the jar's width comfortably inside
        dist *= 0.82
    el = math.radians(elevation_deg)
    target = Vector((0, 0, top * 0.48))
    cam.location = target + Vector((0, -math.cos(el) * dist, math.sin(el) * dist))
    aim(cam, target)


def composite(transparent_path, out_path, backdrop):
    """Write a version of a transparent render on a soft vertical gradient (numpy, no Pillow)."""
    import numpy as np
    img = bpy.data.images.load(str(transparent_path))
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]  # Blender rows run bottom-up
    top = (np.array(backdrop["top"], dtype=np.float32) / 255) ** 2.2
    bot = (np.array(backdrop["bottom"], dtype=np.float32) / 255) ** 2.2
    grad = bot * (1 - t) + top * t
    # pixels from a PNG load as display (sRGB) values; blend in linear then return to sRGB
    rgb = np.clip(px[..., :3], 0, 1) ** 2.2
    a = px[..., 3:4]
    outp = np.concatenate([(rgb * a + grad * (1 - a)) ** (1 / 2.2), np.ones_like(a)], axis=2)
    res = bpy.data.images.new(out_path.stem, w, h, alpha=False)
    res.pixels.foreach_set(outp.ravel())
    res.filepath_raw = str(out_path)
    res.file_format = "PNG"
    res.save()
    bpy.data.images.remove(img)
    bpy.data.images.remove(res)


def view_angles(m):
    rl = m["body_diameter"] / 2 + 0.15
    arc = m["label_width"] / rl
    gap = m["label_seam_gap"] / rl
    return {
        "front": 0.0,
        "back": -(BACK_U - LOGO_U) * arc,
        "side": LOGO_U * arc + gap / 2,  # seam toward camera
        "three-quarter": math.radians(-38),
    }


def main():
    a = args()
    scene, jar, cam, m, top, rig = setup(a.rig, a.samples)
    out = HERE / a.out
    out.mkdir(parents=True, exist_ok=True)
    if jar.animation_data:
        jar.animation_data.action = None
    if a.mode == "stills":
        h = a.height
        w = round(h * 4 / 5)
        scene.render.resolution_x, scene.render.resolution_y = w, h
        frame_camera(cam, top, w / h)
        angles = view_angles(m)
        for name in a.views.split(","):
            jar.rotation_euler.z = angles[name]
            tp = out / f"{name}-transparent.png"
            scene.render.filepath = str(tp)
            bpy.ops.render.render(write_still=True)
            composite(tp, out / f"{name}.png", rig["backdrop"])
    else:
        fw, fh = {"16x9": (1920, 1080), "1x1": (1080, 1080), "9x16": (1080, 1920)}[a.format]
        scale = a.height / 1080 if a.height != 1500 else 1
        scene.render.resolution_x, scene.render.resolution_y = round(fw * scale), round(fh * scale)
        frame_camera(cam, top, fw / fh, fill=0.70)
        fdir = out / a.format
        fdir.mkdir(parents=True, exist_ok=True)
        for f in range(a.frames):
            jar.rotation_euler.z = -math.tau * f / a.frames
            scene.render.filepath = str(fdir / f"{f:04d}.png")
            bpy.ops.render.render(write_still=True)


if __name__=="__main__": main()
