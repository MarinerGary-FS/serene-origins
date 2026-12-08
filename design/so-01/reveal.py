"""Render the cinematic ingredient-reveal image sequence for the homepage.

The shot, over normalised time t (0..1):
  0.00-0.16  close-up on the front label art, a slow drift across the logo
  0.16-0.32  pull back; the jar turns to its ingredients panel and the cap lifts aside
  0.32-0.86  pour: jar slowly turns back toward the front, camera looks a little into the mouth
  0.86-1.00  cap closes, wide finishing shot with the front label facing

Usage:
  python reveal.py --format desktop --frames 120 --out build/reveal
  python reveal.py --format mobile  --frames 120 --out build/reveal
  python reveal.py --format desktop --only 0,40,80 --samples 24   # quick proofs

Writes <out>/<format>/####.png (transparent, with contact shadow) and
<out>/<format>/track.json: per frame, the jar mouth, label centre and jar width
in normalised screen coordinates (x right, y down), used by the web page to
steer the ingredient pours and the label glow.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import HERE, aim, setup, view_angles  # noqa: E402

FORMATS = {
    # resolution, lens shift (jar left of centre on desktop, high on mobile) during the pour
    "desktop": {"size": (1440, 900), "shift": (0.12, 0.0)},
    "mobile": {"size": (750, 1250), "shift": (0.0, -0.10)},
}


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser()
    p.add_argument("--format", default="desktop", choices=FORMATS)
    p.add_argument("--frames", type=int, default=120)
    p.add_argument("--samples", type=int, default=20)
    p.add_argument("--out", default="build/reveal")
    p.add_argument("--only", default="")
    p.add_argument("--track-only", action="store_true", help="write track.json without rendering")
    return p.parse_args(argv)


def smooth(a, b, t):
    x = min(1.0, max(0.0, (t - a) / (b - a)))
    return x * x * (3 - 2 * x)


def lerp(a, b, x):
    return a + (b - a) * x


def keys(t, top, m, fmt):
    """Camera distance (from jar axis), elevation, target height, shift, jar angle, cap lift, focus."""
    R = m["body_diameter"] / 2000
    angles = view_angles(m)
    back = angles["back"]
    label_mid = (m["label_bottom_offset"] + m["label_height"] / 2) / 1000
    portrait = fmt == "mobile"
    # distances: subject height that should fill the frame's short side
    half = math.atan(12 / 85)
    d = lambda h: h / 2 / math.tan(half)
    close, medium, wide = d(0.055 if not portrait else 0.075), d((top + 0.05) / 0.78), d(top / (0.48 if not portrait else 0.42))
    if portrait:
        medium = d((top + 0.05) / 0.55)

    a = smooth(0.0, 0.16, t)          # close-up drift
    b = smooth(0.15, 0.33, t)         # pull back + turn + cap lift
    c = smooth(0.33, 0.86, t)         # pour phase progress
    e = smooth(0.84, 1.0, t)          # wide finish

    dist = lerp(lerp(close * 1.0 + R, close * 0.92 + R, a), medium + R, b)
    dist = lerp(dist, wide + R, e)
    elev = lerp(lerp(lerp(3, 4, a), 17, b), 9, e)
    tz = lerp(lerp(label_mid + 0.004, label_mid + 0.012, a), top * 0.56, b)
    tz = lerp(tz, top * 0.5, e)
    sx, sy = FORMATS[fmt]["shift"]
    shift = (lerp(0, sx, b) * (1 - e), lerp(0, sy, b) * (1 - e) + (-0.06 if portrait else 0) * e)

    # jar: start slightly off front, settle on front, turn to the ingredients panel,
    # drift back toward the front through the pour, finish with the front facing
    ang = lerp(lerp(0.22, 0.0, a), back, b)
    ang = lerp(ang, back - 0.55, c)
    ang = lerp(ang, -math.tau, e) if e > 0 else ang
    lift = smooth(0.22, 0.34, t) * (1 - smooth(0.84, 0.95, t))
    return dist, elev, tz, shift, ang, lift


def main():
    a = args()
    scene, jar, cam, m, top, rig = setup("studio-soft", a.samples)
    if jar.animation_data:
        jar.animation_data.action = None
    if m["body_diameter"] is None:
        m["body_diameter"] = (m["label_width"] + m["label_seam_gap"]) / math.pi
    cap = bpy.data.objects["Cap pivot"]
    mw = cap.matrix_world.copy()
    cap.parent = None
    cap.matrix_world = mw
    cap_rest = cap.location.copy()
    # no shadow-catcher floor: the page draws its own soft contact shadow under the jar
    for o in bpy.data.objects:
        if getattr(o, "is_shadow_catcher", False):
            o.hide_render = True

    W, H = FORMATS[a.format]["size"]
    scene.render.resolution_x, scene.render.resolution_y = W, H
    cam.data.sensor_fit = "VERTICAL" if W >= H else "HORIZONTAL"
    cam.data.sensor_height = 24
    cam.data.sensor_width = 24
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 4.0
    scene.cycles.samples = a.samples

    out = HERE / a.out / a.format
    out.mkdir(parents=True, exist_ok=True)
    R = m["body_diameter"] / 2000
    only = {int(x) for x in a.only.split(",") if x}
    track = []
    for f in range(a.frames):
        t = f / (a.frames - 1)
        dist, elev, tz, shift, ang, lift = keys(t, top, m, a.format)
        el = math.radians(elev)
        target = Vector((0, 0, tz))
        cam.location = target + Vector((0, -math.cos(el) * dist, math.sin(el) * dist))
        aim(cam, target)
        cam.data.shift_x, cam.data.shift_y = shift
        cam.data.dof.focus_distance = max(0.05, dist - R)
        cam.data.dof.aperture_fstop = lerp(2.8, 8.0, smooth(0.12, 0.34, t))
        jar.rotation_euler.z = ang
        # cap: rises, slides back-left, tilts toward camera so its rim reads
        cap.location = cap_rest + Vector((-0.045 * lift, 0.03 * lift, 0.048 * lift))
        cap.rotation_euler = (math.radians(-14) * lift, math.radians(-10) * lift, 0)
        bpy.context.view_layer.update()
        mouth = world_to_camera_view(scene, cam, Vector((0, 0, cap_rest.z)))
        label = world_to_camera_view(scene, cam, Vector((0, -R, (m["label_bottom_offset"] + m["label_height"] / 2) / 1000)))
        lft = world_to_camera_view(scene, cam, Vector((-R, 0, tz)))
        rgt = world_to_camera_view(scene, cam, Vector((R, 0, tz)))
        base = world_to_camera_view(scene, cam, Vector((0, 0, 0)))
        track.append({"m": [round(mouth.x, 4), round(1 - mouth.y, 4)],
                      "l": [round(label.x, 4), round(1 - label.y, 4)],
                      "w": round(rgt.x - lft.x, 4), "b": [round(base.x, 4), round(1 - base.y, 4)],
                      "lift": round(lift, 3)})
        if a.track_only or (only and f not in only):
            continue
        scene.render.filepath = str(out / f"{f:04d}.png")
        bpy.ops.render.render(write_still=True)
    (out / "track.json").write_text(json.dumps({"frames": a.frames, "size": [W, H], "track": track}))


if __name__ == "__main__":
    main()
