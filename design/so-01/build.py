"""Build the SO-01 jar from the supplied label and video-estimated proportions."""
import math
from pathlib import Path

import bpy
from mathutils import Vector

source = Path(__file__).resolve().parent
web = source.parents[1] / "public/ingredient-preview/preview/product-experience"
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)


def material(name, color, roughness, coat=0):
    result = bpy.data.materials.new(name)
    result.use_nodes = True
    shader = result.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Coat Weight"].default_value = coat
    shader.inputs["Coat Roughness"].default_value = .13
    return result


def pivot(name, parent=None, height=0):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location.z = height
    return obj


def lathe(name, profile, surface, parent, segments=128, ribs=0, start=0, arc=math.tau):
    vertices, faces = [], []
    columns = segments + 1
    for radius, height in profile:
        for i in range(columns):
            angle = start + arc * i / segments
            grip = min(1, max(0, height / .06), max(0, (.55 - height) / .07))
            bump = ribs * grip * radius * (1 - math.cos(angle * 112)) / 2
            vertices.append(((radius - bump) * math.sin(angle), -(radius - bump) * math.cos(angle), height))
    for row in range(len(profile) - 1):
        for i in range(segments):
            a = row * columns + i
            faces.append((a, a + 1, a + columns + 1, a + columns))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    uv = mesh.uv_layers.new(name="Wrap")
    for polygon in mesh.polygons:
        polygon.use_smooth = True
        for index in polygon.loop_indices:
            row, col = divmod(mesh.loops[index].vertex_index, columns)
            uv.data[index].uv = (col / segments, row / (len(profile) - 1))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.data.materials.append(surface)
    return obj


plastic = material("Black plastic", (.014, .016, .015), .34)
lid = material("Ribbed black cap", (.018, .019, .018), .39)
wrap = material("Gloss-coated printed wrap", (.1, .1, .1), .28, .42)
texture = wrap.node_tree.nodes.new("ShaderNodeTexImage")
texture.image = bpy.data.images.load(str(source / "label.png"))
texture.image.pack()
wrap.node_tree.links.new(texture.outputs["Color"], wrap.node_tree.nodes.get("Principled BSDF").inputs["Base Color"])

jar = pivot("Jar pivot")
cap = pivot("Cap pivot", jar, 2.44)
lathe("Body and neck", [
    (.001, 0), (.82, 0), (.94, .018), (.987, .07), (1, .15),
    (1, 2.24), (.998, 2.38), (.984, 2.44), (.95, 2.48),
    (.86, 2.49), (.85, 2.54), (.85, 2.60), (.73, 2.60), (.73, 2.19), (.001, 2.19)
], plastic, jar)
lathe("Cap", [
    (.001, .005), (.91, .005), (.97, .018), (.985, .043), (.988, .075),
    (.988, .45), (.981, .51), (.95, .55), (.88, .57), (.001, .57)
], lid, cap, 448, .021)
# The print face is approximately 26% across the source. The video shows a narrow seam gap.
arc = math.tau - .035
lathe("Printed label", [(1.002, .18), (1.002, 2.26)], wrap, jar,
      start=-arc * .30, arc=arc)

bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=str(web / "jar.glb"), export_format="GLB",
                          export_animation_mode="ACTIONS")


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def softbox(name, location, power, size, height):
    data = bpy.data.lights.new(name, "AREA")
    data.energy, data.shape = power, "RECTANGLE"
    data.size, data.size_y = size, height
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    aim(obj, (0, 0, 1.45))


softbox("Key strip", (-4, -4, 4), 430, 1.2, 5.5)
softbox("Fill", (4, -3, 3), 155, 3, 5)
softbox("Rim", (1, 2, 5), 340, 2, 4)
bpy.ops.object.camera_add(location=(0, -8.8, 3.05))
camera = bpy.context.object
camera.data.type = "ORTHO"
camera.data.ortho_scale = 3.85
aim(camera, (0, 0, 1.5))
scene = bpy.context.scene
scene.camera = camera
scene.render.engine = "CYCLES"
scene.cycles.samples = 20
scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.world.color = (.18, .18, .18)
scene.render.resolution_x = 720
scene.render.resolution_y = 820
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"
bpy.context.preferences.filepaths.save_version = 0
for name, angle in (("front", 0), ("back", -2.95), ("side", 1.9), ("three-quarter", -.46)):
    jar.rotation_euler.z = angle
    scene.render.filepath = str(source / f"{name}.png")
    bpy.ops.render.render(write_still=True)

scene.frame_start = 1
scene.frame_end = 72
scene.render.fps = 24
jar.rotation_euler.z = 0
jar.keyframe_insert(data_path="rotation_euler", frame=1)
jar.rotation_euler.z = -math.tau
jar.keyframe_insert(data_path="rotation_euler", frame=73)
for keyframe in jar.animation_data.action.layers[0].strips[0].channelbag(jar.animation_data.action_slot).fcurves[2].keyframe_points:
    keyframe.interpolation = "LINEAR"
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(source / "Serene-Origins-SO-01.blend"))
