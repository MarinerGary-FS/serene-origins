"""Seven SO-01 ingredient visuals, built procedurally so they can be re-lit, re-rendered and
animated with the jar. Botanicals are modelled to be recognisable; the four nutrients are
ILLUSTRATIVE forms only and must be labelled as such wherever they are shown.

  python ingredients.py [--size 1200] [--samples 64] [--rig brand-forest] [--only reishi,zinc]

Writes design/so-01/ingredients/<slug>.blend, renders/ingredients/<slug>.png and
<slug>-transparent.png. Amounts are not baked into images; they come from the label.
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path


import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

INGREDIENTS = {
    "lysine": {"name": "Lysine", "kind": "illustrative"},
    "olive-leaf": {"name": "Olive Leaf Extract", "kind": "botanical"},
    "reishi": {"name": "Reishi Mushroom Extract", "kind": "botanical"},
    "astragalus": {"name": "Astragalus Extract", "kind": "botanical"},
    "zinc": {"name": "Zinc", "kind": "illustrative"},
    "vitamin-d3": {"name": "Vitamin D3", "kind": "illustrative"},
    "selenium": {"name": "Selenium", "kind": "illustrative"},
}


# ---------- helpers ----------
def mat(name, color, rough=0.5, metal=0.0, coat=0.0, trans=0.0, ior=1.45, emit=None, emit_strength=0.0, sss=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Transmission Weight"].default_value = trans
    b.inputs["IOR"].default_value = ior
    b.inputs["Subsurface Weight"].default_value = sss
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = emit_strength
    return m


def link(obj, parent=None):
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    return obj


def mesh_obj(name, bm, material, parent=None, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    o = bpy.data.objects.new(name, me)
    o.data.materials.append(material)
    return link(o, parent)


def add_subsurf(o, levels=2):
    mod = o.modifiers.new("Subdivision", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    return o


def nodes_gradient_bands(m, colors, scale=1.0, wobble=0.15, kind="SPHERICAL"):
    """Base colour from concentric bands (used for reishi growth rings, astragalus slices)."""
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 6
    mix = nt.nodes.new("ShaderNodeVectorMath")
    mix.operation = "ADD"
    sc = nt.nodes.new("ShaderNodeVectorMath")
    sc.operation = "SCALE"
    sc.inputs["Scale"].default_value = wobble
    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = kind
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = colors[0][0], (*colors[0][1], 1)
    els[1].position, els[1].color = colors[-1][0], (*colors[-1][1], 1)
    for pos, col in colors[1:-1]:
        e = els.new(pos)
        e.color = (*col, 1)
    L = nt.links.new
    L(tc.outputs["Object"], mp.inputs["Vector"])
    L(noise.outputs["Color"], sc.inputs[0])
    L(mp.outputs["Vector"], mix.inputs[0])
    L(sc.outputs["Vector"], mix.inputs[1])
    L(mix.outputs["Vector"], grad.inputs["Vector"])
    inv = nt.nodes.new("ShaderNodeMath")  # spherical gradient is 1 at the centre; ramp runs centre -> edge
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    L(grad.outputs["Fac"], inv.inputs[1])
    L(inv.outputs[0], ramp.inputs["Fac"])
    L(ramp.outputs["Color"], b.inputs["Base Color"])
    return ramp


# ---------- botanicals ----------
def leaf_bm(length, width, curl=0.25, fold=0.18, segs=24, rings=8, tip=1.6):
    """Lanceolate leaf in +Y with a midrib fold and a gentle curl."""
    bm = bmesh.new()
    rows = []
    for i in range(segs + 1):
        t = i / segs
        half = width / 2 * (math.sin(math.pi * t ** (1 / tip)) ** 0.9)
        row = []
        for j in range(-rings, rings + 1):
            s = j / rings
            x = s * half
            y = t * length
            z = -abs(s) * half * fold * 2 + curl * length * (t ** 2) * 0.5
            row.append(bm.verts.new((x, y, z)))
        rows.append(row)
    for i in range(segs):
        for j in range(2 * rings):
            bm.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.0006)
    return bm


def stem_bm(points, radius):
    bm = bmesh.new()
    prev = None
    n = 8
    for k, p in enumerate(points):
        p = Vector(p)
        d = (Vector(points[min(k + 1, len(points) - 1)]) - Vector(points[max(k - 1, 0)])).normalized()
        a = d.orthogonal().normalized()
        b = d.cross(a)
        r = radius * (1 - 0.55 * k / (len(points) - 1))
        ring = [bm.verts.new(p + (a * math.cos(t) + b * math.sin(t)) * r)
                for t in [i * math.tau / n for i in range(n)]]
        if prev:
            for i in range(n):
                bm.faces.new((prev[i], prev[(i + 1) % n], ring[(i + 1) % n], ring[i]))
        prev = ring
    return bm


def olive_leaf(root):
    rnd = random.Random(7)
    top = mat("Olive leaf upper", (0.11, 0.17, 0.08), 0.45, coat=0.3, sss=0.05)
    under = mat("Olive leaf underside (silvery)", (0.42, 0.45, 0.38), 0.75)
    wood = mat("Olive twig", (0.17, 0.13, 0.09), 0.7)
    pts = [(0, 0, 0.0), (0.004, 0.035, 0.002), (0.006, 0.07, 0.006), (0.004, 0.105, 0.012), (0.0, 0.14, 0.02)]
    stem = mesh_obj("Olive twig", stem_bm(pts, 0.0022), wood, root)
    leaves = []
    for k in range(9):
        t = 0.12 + 0.86 * k / 8
        idx = t * (len(pts) - 1)
        i0 = min(int(idx), len(pts) - 2)
        f = idx - i0
        base = Vector(pts[i0]).lerp(Vector(pts[i0 + 1]), f)
        side = 1 if k % 2 == 0 else -1
        L = 0.055 + rnd.uniform(-0.006, 0.006) - 0.012 * (k / 8)
        bm = leaf_bm(L, L * 0.2, curl=rnd.uniform(0.15, 0.35), fold=0.22)
        o = mesh_obj(f"Olive leaf {k + 1}", bm, top, root)
        o.data.materials.append(under)
        # underside faces get the silver material: faces whose normal points down
        for p in o.data.polygons:
            p.material_index = 1 if p.normal.z < -0.2 else 0
        o.location = base
        o.rotation_euler = Euler((rnd.uniform(-0.35, 0.1), rnd.uniform(-0.6, 0.6),
                                  -side * rnd.uniform(0.55, 0.95)), "XYZ")
        if k == 8:
            o.rotation_euler = Euler((0.15, 0, 0), "XYZ")
        add_subsurf(o, 1)
        leaves.append(o)
    # a few small green-black olives for recognisability
    fruit = mat("Olive fruit", (0.09, 0.12, 0.035), 0.3, coat=0.5)
    for k, (x, y, z) in enumerate([(0.012, 0.05, -0.006), (0.018, 0.058, -0.002)]):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0085, location=(x, y, z + 0.004), segments=32, ring_count=16)
        o = bpy.context.object
        o.scale = (0.82, 1.15, 0.82)
        o.data.materials.append(fruit)
        bpy.ops.object.shade_smooth()
        o.parent = root
    root.rotation_euler = Euler((math.radians(62), 0, math.radians(-28)), "XYZ")
    root.location = (0.0, 0.0, 0.035)
    return 0.15


def reishi(root):
    """Lacquered kidney-shaped cap with growth rings, pale margin and lateral stipe."""
    lacquer = mat("Reishi cap lacquer", (0.25, 0.05, 0.03), 0.18, coat=1.0)
    nodes_gradient_bands(lacquer, [
        (0.0, (0.10, 0.02, 0.012)), (0.30, (0.22, 0.045, 0.02)), (0.36, (0.13, 0.03, 0.015)),
        (0.50, (0.30, 0.07, 0.03)), (0.56, (0.17, 0.04, 0.02)), (0.70, (0.36, 0.12, 0.04)),
        (0.80, (0.55, 0.28, 0.07)), (0.90, (0.78, 0.62, 0.30)), (1.0, (0.86, 0.78, 0.55))],
        scale=1 / 0.055, wobble=0.06)
    pore = mat("Reishi pore surface", (0.62, 0.52, 0.36), 0.9)
    rnd = random.Random(3)

    def cap(name, R, depth, loc, rot, sc=1.0):
        bm = bmesh.new()
        rings, segs = 20, 96
        grid = []
        for i in range(rings + 1):
            r = R * i / rings
            row = []
            for j in range(segs):
                a = j * math.tau / segs
                # kidney: notch at the stipe side (-Y)
                k = 1 - 0.28 * math.exp(-((a - 1.5 * math.pi) ** 2) / 0.12) if i else 1
                rr = r * k * (1 + 0.04 * math.sin(5 * a + rnd.random()))
                ripple = 0.0012 * math.sin(i * 1.7) * (i > 3)
                z = depth * (1 - (i / rings) ** 1.6) + ripple
                row.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a) * 0.86, z)))
            grid.append(row)
        for i in range(rings):
            for j in range(segs):
                bm.faces.new((grid[i][j], grid[i][(j + 1) % segs], grid[i + 1][(j + 1) % segs], grid[i + 1][j]))
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.0045)
        o = mesh_obj(name, bm, lacquer, root)
        o.data.materials.append(pore)
        for p in o.data.polygons:
            p.material_index = 1 if p.normal.z < -0.3 else 0
        o.location, o.rotation_euler, o.scale = loc, rot, (sc, sc, sc)
        add_subsurf(o, 1)
        return o

    cap("Reishi cap", 0.055, 0.012, (0, 0, 0.03), Euler((0.35, 0.0, 0.2)))
    cap("Reishi cap small", 0.034, 0.008, (0.045, -0.03, 0.012), Euler((0.2, -0.25, -0.7)))
    pts = [(0, -0.03, 0.028), (0.0, -0.05, 0.018), (0.004, -0.065, 0.006), (0.008, -0.075, 0.0)]
    stipe_mat = mat("Reishi stipe lacquer", (0.16, 0.035, 0.02), 0.2, coat=1.0)
    pts = [(x, y + 0.012, z - 0.004) for x, y, z in pts]  # stipe attaches behind the notch
    s = mesh_obj("Reishi stipe", stem_bm(pts, 0.0065), stipe_mat, root)
    add_subsurf(s, 1)
    root.rotation_euler = Euler((math.radians(38), 0, math.radians(15)), "XYZ")
    root.location = (0, 0, 0.05)
    return 0.13


def astragalus(root):
    """Dried root slices: long oblique ovals, pale yellow core, radial rays, tan bark rim."""
    sl = mat("Astragalus slice", (0.85, 0.72, 0.42), 0.85, sss=0.1)
    nodes_gradient_bands(sl, [
        (0.0, (0.80, 0.66, 0.30)), (0.18, (0.86, 0.75, 0.45)), (0.55, (0.92, 0.84, 0.60)),
        (0.80, (0.88, 0.78, 0.52)), (0.86, (0.48, 0.34, 0.18)), (1.0, (0.36, 0.25, 0.13))],
        scale=1 / 0.016, wobble=0.12)
    # radial rays via a wave texture multiplied in
    nt = sl.node_tree
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "RINGS"
    wave.rings_direction = "SPHERICAL"
    wave.inputs["Scale"].default_value = 0.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 140
    nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    rnd = random.Random(11)
    for k in range(7):
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.016, depth=0.0035)
        o = bpy.context.object
        o.name = f"Astragalus slice {k + 1}"
        o.scale = (1.0, rnd.uniform(3.2, 4.4), 1)  # oblique cut gives long ovals
        o.data.materials.append(sl)
        bpy.ops.object.shade_smooth()
        bev = o.modifiers.new("Bevel", "BEVEL")
        bev.width = 0.0012
        bev.segments = 3
        o.parent = root
        ang = math.radians(-36 + k * 12)
        o.location = (math.sin(ang) * 0.03, math.cos(ang) * 0.005 - 0.01, 0.002 + k * 0.0036)
        o.rotation_euler = Euler((rnd.uniform(-0.05, 0.05), rnd.uniform(-0.04, 0.04), ang), "XYZ")
    root.rotation_euler = Euler((math.radians(55), 0, 0), "XYZ")
    root.location = (0, 0, 0.06)
    return 0.15


# ---------- illustrative nutrients ----------
def lysine(root):
    """Illustrative: a softly curving chain of pearl beads (a nod to amino-acid chains)."""
    pearl = mat("Lysine pearl (illustrative)", (0.93, 0.90, 0.84), 0.22, coat=0.8, sss=0.25)
    gold = mat("Gold link", (1.0, 0.76, 0.42), 0.25, metal=1.0)
    prev = None
    n = 11
    for k in range(n):
        t = k / (n - 1)
        p = Vector((0.07 * math.sin(t * math.pi * 1.4) - 0.03, 0, 0.02 + 0.11 * t))
        r = 0.011 if k % 3 else 0.014
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=p, segments=48, ring_count=24)
        o = bpy.context.object
        o.data.materials.append(pearl)
        bpy.ops.object.shade_smooth()
        o.parent = root
        if prev is not None:
            mid, d = (p + prev) / 2, (p - prev)
            bpy.ops.mesh.primitive_cylinder_add(radius=0.0018, depth=d.length, location=mid, vertices=16)
            c = bpy.context.object
            c.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
            c.data.materials.append(gold)
            c.parent = root
        prev = p
    return 0.15


def zinc(root):
    """Illustrative: brushed metal hexagonal tablets (a nod to zinc's hexagonal crystal habit)."""
    metal = mat("Zinc brushed metal (illustrative)", (0.78, 0.80, 0.82), 0.28, metal=1.0)
    nt = metal.node_tree
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 400
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1, 60, 1)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.inputs["To Min"].default_value, rmap.inputs["To Max"].default_value = 0.18, 0.38
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], nt.nodes["Principled BSDF"].inputs["Roughness"])
    for k, (x, z, s, rx, rz) in enumerate([(0, 0.05, 1.0, 0.95, 0.2), (0.042, 0.022, 0.7, 1.2, -0.5),
                                           (-0.04, 0.018, 0.6, 0.6, 0.9)]):
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.035 * s, depth=0.012 * s, location=(x, 0, z))
        o = bpy.context.object
        o.rotation_euler = (rx, 0, rz)
        bev = o.modifiers.new("Bevel", "BEVEL")
        bev.width, bev.segments = 0.0015 * s, 4
        o.data.materials.append(metal)
        bpy.ops.object.shade_smooth()
        o.data.shade_smooth_by_angle(angle=math.radians(40)) if hasattr(o.data, "shade_smooth_by_angle") else None
        o.parent = root
    return 0.12


def vitamin_d3(root):
    """Illustrative: a warm, sunlit amber glass sphere with a soft inner glow."""
    glass = mat("D3 amber glass (illustrative)", (1.0, 0.72, 0.30), 0.04, trans=1.0, ior=1.5)
    core = mat("D3 inner glow", (1.0, 0.8, 0.45), 0.5, emit=(1.0, 0.74, 0.38), emit_strength=6.0)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.04, location=(0, 0, 0.05), segments=96, ring_count=48)
    o = bpy.context.object
    o.data.materials.append(glass)
    bpy.ops.object.shade_smooth()
    o.parent = root
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.012, location=(0, 0, 0.05), segments=48, ring_count=24)
    c = bpy.context.object
    c.data.materials.append(core)
    bpy.ops.object.shade_smooth()
    c.parent = root
    for k in range(3):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.052 + k * 0.009, minor_radius=0.0006,
                                         location=(0, 0, 0.05), rotation=(1.2 + k * 0.25, 0.3 * k, 0))
        t = bpy.context.object
        t.data.materials.append(core)
        t.parent = root
    return 0.13


def selenium(root):
    """Illustrative: faceted deep-red glass forms (selenium's familiar red allotrope colour)."""
    glass = mat("Selenium red glass (illustrative)", (0.55, 0.04, 0.05), 0.03, trans=1.0, ior=1.6)
    dark = mat("Selenium graphite (illustrative)", (0.05, 0.05, 0.055), 0.2, metal=0.8)
    for k, (x, z, s, m) in enumerate([(0, 0.045, 1.0, glass), (0.04, 0.02, 0.55, dark), (-0.038, 0.018, 0.6, glass)]):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.034 * s, location=(x, 0, z))
        o = bpy.context.object
        o.scale = (1, 1, 1.35)
        o.rotation_euler = (0.3 * k, 0.5, 0.2 * k)
        o.data.materials.append(m)
        o.parent = root
    return 0.12


BUILDERS = {"lysine": lysine, "olive-leaf": olive_leaf, "reishi": reishi, "astragalus": astragalus,
            "zinc": zinc, "vitamin-d3": vitamin_d3, "selenium": selenium}


def scene_for(slug, rig_name, size, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    root = bpy.data.objects.new(f"{slug} root", None)
    scene.collection.objects.link(root)
    subject = BUILDERS[slug](root)
    bpy.context.view_layer.update()

    rig = json.loads((HERE / "lighting.json").read_text())[rig_name]
    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (*rig["world"]["color"], 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = rig["world"]["strength"]
    scene.world = world
    # ingredients are ~1/3 the jar's size, so the jar rig is scaled down around them
    for spec in rig["lights"]:
        d = bpy.data.lights.new(spec["name"], "AREA")
        d.shape = "RECTANGLE"
        d.size, d.size_y = spec["size"][0] * 0.8, spec["size"][1] * 0.6
        d.energy, d.color = spec["power"] * 0.5, spec["color"]
        o = bpy.data.objects.new(spec["name"], d)
        scene.collection.objects.link(o)
        o.location = Vector(spec["location"]) * 0.6
        o.rotation_euler = (Vector((0, 0, 0.05)) - o.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.mesh.primitive_plane_add(size=2)
    bpy.context.object.is_shadow_catcher = True

    # frame the subject's bounding box
    pts = []
    for o in scene.objects:
        if o.type == "MESH" and not o.is_shadow_catcher:
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    centre, extent = (lo + hi) / 2, max((hi - lo).x, (hi - lo).z, 0.04)
    cam_d = bpy.data.cameras.new("cam")
    cam_d.lens = 85
    cam_d.sensor_fit = "VERTICAL"
    cam_d.sensor_height = 24
    cam = bpy.data.objects.new("cam", cam_d)
    scene.collection.objects.link(cam)
    dist = extent / 0.68 / 2 / math.tan(math.atan(12 / 85))
    el = math.radians(12)
    cam.location = centre + Vector((0, -math.cos(el) * dist, math.sin(el) * dist))
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene["so01_ingredient"] = json.dumps(INGREDIENTS[slug])
    return scene, rig


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser()
    p.add_argument("--size", type=int, default=1200)
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--rig", default="brand-forest")
    p.add_argument("--only", default=",".join(INGREDIENTS))
    p.add_argument("--no-render", action="store_true")
    a = p.parse_args(argv)
    from render import composite  # same backdrop compositor as the jar stills
    (HERE / "ingredients").mkdir(exist_ok=True)
    out = HERE / "renders/ingredients"
    out.mkdir(parents=True, exist_ok=True)
    for slug in a.only.split(","):
        scene, rig = scene_for(slug, a.rig, a.size, a.samples)
        bpy.ops.wm.save_as_mainfile(filepath=str(HERE / f"ingredients/{slug}.blend"), compress=True)
        if a.no_render:
            continue
        tp = out / f"{slug}-transparent.png"
        scene.render.filepath = str(tp)
        bpy.ops.render.render(write_still=True)
        composite(tp, out / f"{slug}.png", rig["backdrop"])


if __name__ == "__main__":
    main()
