"""Render one cinematic test frame. Runs inside Blender:

blender --background --factory-startup --python-exit-code 1 \
        --python scripts/render_test.py -- <config.json> <output.png>
"""
import json
import sys

import bpy
from mathutils import Vector


def enable_gpu(scene, backend):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = backend
    prefs.refresh_devices()
    gpus = [d for d in prefs.devices if d.type == backend]
    if not gpus:
        raise RuntimeError(f"No {backend} GPU found. In Colab: Runtime > Change runtime type > GPU.")
    for device in prefs.devices:
        device.use = device.type == backend
    scene.cycles.device = "GPU"
    print("Rendering on:", ", ".join(d.name for d in gpus))


def material(name, color, roughness):
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:
        mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def area_light(name, location, color, energy, size):
    light = bpy.data.lights.new(name, "AREA")
    light.color, light.energy, light.size = color, energy, size
    obj = bpy.data.objects.new(name, light)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    look_at(obj, (0, 0, 1))


def build_scene(scene):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()

    bpy.ops.mesh.primitive_plane_add(size=40)
    bpy.context.object.data.materials.append(material("floor", (0.03, 0.035, 0.05), 0.35))

    bpy.ops.mesh.primitive_monkey_add(size=2, location=(0, 0, 1.2))
    subject = bpy.context.object
    subject.modifiers.new("smooth", "SUBSURF").render_levels = 3
    for polygon in subject.data.polygons:
        polygon.use_smooth = True
    subject.data.materials.append(material("subject", (0.6, 0.25, 0.08), 0.4))

    world = bpy.data.worlds.new("night")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.01, 0.015, 0.03, 1.0)

    area_light("key", (4, -4, 5), (1.0, 0.75, 0.5), 600, 2)
    area_light("fill", (-5, -3, 2), (0.4, 0.55, 1.0), 120, 4)
    area_light("rim", (-2, 4, 4), (0.3, 0.6, 1.0), 500, 1)

    camera = bpy.data.cameras.new("camera")
    camera.lens = 70
    camera.dof.use_dof = True
    camera.dof.focus_object = subject
    camera.dof.aperture_fstop = 1.8
    obj = bpy.data.objects.new("camera", camera)
    bpy.context.collection.objects.link(obj)
    obj.location = (2.5, -8, 2.2)
    look_at(obj, (0, 0, 1.2))
    scene.camera = obj


def main():
    config_path, output_path = sys.argv[sys.argv.index("--") + 1:]
    with open(config_path, encoding="utf-8") as handle:
        config = json.load(handle)
    production = config["production"]
    cycles = config["render"]["cycles"]

    scene = bpy.context.scene
    build_scene(scene)

    scene.render.engine = production["render_engine"]
    enable_gpu(scene, cycles["device"])
    scene.cycles.samples = 256
    scene.cycles.use_denoising = cycles["use_denoising"]
    scene.render.resolution_x = production["resolution"]["width"]
    scene.render.resolution_y = production["resolution"]["height"]
    scene.render.resolution_percentage = 100
    scene.render.fps = production["frame_rate"]
    scene.view_settings.view_transform = "AgX"
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = output_path
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
