"""10 s assembly animation of a cutaway turbofan. Runs inside Blender:

blender ... --python scripts/engine_scene.py -- <config.json> <output_dir> <preview|final>
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.append(str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from render_test import enable_gpu, material  # noqa: E402

FRAMES = 240
AXIS_Z = 2.4
CUT = (math.radians(255), math.radians(475))  # casing arc; the gap (105-255 deg) faces the camera (-Y)
PARTS = []  # (empty, start_frame, duration, offset, spin_speed)


def metal(name, color, roughness, metallic=1.0):
    mat = material(name, color, roughness)
    mat.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = metallic
    return mat


def emitter(name, color, strength):
    mat = material(name, color, 0.5)
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength
    return mat


def mesh_object(name, verts, faces, mat, parent=None, bevel=0.0):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(mat)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    mesh.set_sharp_from_angle(angle=math.radians(35))
    return link(name, mesh, parent, bevel)


def link(name, data, parent=None, bevel=0.0):
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    if bevel:
        mod = obj.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments, mod.limit_method = bevel, 2, "ANGLE"
    return obj


def polar(x, r, angle):
    """Point around the engine axis (X). Angle 0 is +Y, 90 degrees is up."""
    return (x, r * math.cos(angle), r * math.sin(angle))


def revolve(name, profile, mat, parent, arc=(0, math.tau), steps=128, bevel=0.008):
    """Revolve a closed (x, radius) outline around the X axis."""
    full = arc[1] - arc[0] >= math.tau - 1e-6
    rings = steps if full else steps + 1
    n = len(profile)
    verts = [polar(x, r, arc[0] + (arc[1] - arc[0]) * i / steps)
             for i in range(rings) for x, r in profile]
    faces = []
    for i in range(steps):
        a, b = i * n, ((i + 1) % rings) * n
        faces += [(a + j, a + (j + 1) % n, b + (j + 1) % n, b + j) for j in range(n)]
    if not full:
        faces += [tuple(reversed(range(n))), tuple((rings - 1) * n + j for j in range(n))]
    return mesh_object(name, verts, faces, mat, parent, bevel)


def band(name, x0, x1, r0, r1, thick, mat, parent, **kw):
    return revolve(name, [(x0, r0), (x1, r1), (x1, r1 + thick), (x0, r0 + thick)], mat, parent, **kw)


def blade_mesh(name, root, tip, chord0, chord1, twist0, twist1, mat, sweep=0.0):
    spans, points = 12, 10
    verts = []
    for s in range(spans + 1):
        t = s / spans
        radius = root + (tip - root) * t
        chord = chord0 + (chord1 - chord0) * t
        twist = math.radians(twist0 + (twist1 - twist0) * t)
        outline = []
        for side in (1, -1):
            for i in range(points):
                u = i / points if side == 1 else 1 - i / points
                thickness = 0.07 * chord * math.sin(math.pi * u) * (1 - 0.5 * t)
                camber = 0.12 * chord * math.sin(math.pi * u)
                outline.append(((u - 0.5) * chord, camber + side * thickness / 2))
        for cx, cy in outline:
            x = cx * math.cos(twist) - cy * math.sin(twist) + sweep * t * t
            y = cx * math.sin(twist) + cy * math.cos(twist)
            verts.append((x, y, radius))
    n = 2 * points
    faces = [(s * n + j, s * n + (j + 1) % n, (s + 1) * n + (j + 1) % n, (s + 1) * n + j)
             for s in range(spans) for j in range(n)]
    faces += [tuple(reversed(range(n))), tuple(spans * n + j for j in range(n))]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(mat)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    mesh.set_sharp_from_angle(angle=math.radians(50))
    return mesh


def blade_row(parent, x, count, mesh):
    for i in range(count):
        obj = link("blade", mesh, parent)
        obj.location.x = x
        obj.rotation_euler.x = math.tau * i / count


def module(name, start, offset, duration=42, spin=0.0):
    empty = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(empty)
    PARTS.append((empty, start, duration, Vector(offset), spin))
    return empty


def bolts(parent, x, radius, count, mat, arc=CUT):
    mesh = None
    for i in range(count):
        angle = arc[0] + (arc[1] - arc[0]) * (i + 0.5) / count
        if mesh is None:
            verts = [(px, 0.022 * math.cos(k * math.pi / 3), 0.022 * math.sin(k * math.pi / 3))
                     for px in (-0.05, 0.05) for k in range(6)]
            faces = [(k, (k + 1) % 6, (k + 1) % 6 + 6, k + 6) for k in range(6)]
            faces += [tuple(reversed(range(6))), tuple(range(6, 12))]
            mesh = bpy.data.meshes.new("bolt")
            mesh.from_pydata(verts, [], faces)
            mesh.materials.append(mat)
        obj = link("bolt", mesh, parent)
        obj.location = polar(x, radius, angle)


def pipe(parent, points, radius, mat):
    curve = bpy.data.curves.new("pipe", "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", radius, 4
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for bp, co in zip(spline.bezier_points, points):
        bp.co = co
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    curve.materials.append(mat)
    link("pipe", curve, parent)


def build_engine():
    random.seed(7)
    titanium = metal("titanium", (0.42, 0.44, 0.47), 0.28)
    steel = metal("steel", (0.62, 0.63, 0.65), 0.18)
    dark = metal("composite", (0.025, 0.028, 0.035), 0.32, 0.6)
    paint = metal("nacelle", (0.72, 0.75, 0.8), 0.22, 0.35)
    nickel = metal("nickel", (0.55, 0.36, 0.18), 0.3)
    hot = metal("heat tint", (0.25, 0.14, 0.22), 0.25)
    copper = metal("copper", (0.75, 0.32, 0.16), 0.24)
    blue = metal("anodized", (0.03, 0.16, 0.55), 0.25)
    flame = emitter("flame", (1.0, 0.28, 0.03), 5.0)

    shaft = module("shaft", 1, (0, 0, -3.2), 36, spin=1.0)
    revolve("shaft", [(-2.5, 0.001), (3.1, 0.001), (3.1, 0.13), (-2.5, 0.13)], steel, shaft)
    for x in (-1.9, -0.4, 1.1, 2.3):
        band("collar", x, x + 0.12, 0.13, 0.13, 0.07, blue, shaft)

    # low-pressure then high-pressure compressor, sliding in from the front
    stages = [(-1.75, 0.92, 30), (-1.45, 0.86, 34), (-1.10, 0.80, 38), (-0.80, 0.74, 40),
              (-0.52, 0.69, 44), (-0.26, 0.65, 46), (-0.02, 0.61, 48), (0.20, 0.58, 50)]
    for i, (x, tip, count) in enumerate(stages):
        part = module(f"compressor{i}", 24 + i * 9, (-5.5, 0, 0), spin=1.0)
        root = 0.28 + i * 0.022
        revolve("disc", [(x - 0.07, 0.14), (x + 0.07, 0.14), (x + 0.08, root), (x - 0.08, root)], titanium, part)
        blade_row(part, x, count, blade_mesh("cb", root - 0.01, tip, 0.17, 0.12, 30, 52, steel))

    combustor = module("combustor", 96, (0, 0, 4.5))
    band("liner outer", 0.42, 1.12, 0.72, 0.62, 0.035, nickel, combustor, arc=CUT)
    band("liner inner", 0.42, 1.12, 0.34, 0.38, 0.035, nickel, combustor)
    for i in range(20):
        angle = math.tau * i / 20
        pipe(combustor, [polar(0.22, 0.86, angle), polar(0.34, 0.68, angle), polar(0.5, 0.54, angle)], 0.022, copper)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.055, location=polar(0.68, 0.52, angle))
        glow = bpy.context.object
        glow.scale.x = 2.4
        glow.data.materials.append(flame)
        glow.parent = combustor

    turbines = [(1.30, 0.66, 56, hot), (1.56, 0.70, 60, hot), (1.90, 0.76, 52, nickel),
                (2.18, 0.82, 56, nickel), (2.46, 0.86, 60, nickel)]
    for i, (x, tip, count, mat) in enumerate(turbines):
        part = module(f"turbine{i}", 108 + i * 8, (5.5, 0, 0), spin=1.0)
        revolve("disc", [(x - 0.07, 0.14), (x + 0.07, 0.14), (x + 0.08, 0.38), (x - 0.08, 0.38)], titanium, part)
        blade_row(part, x, count, blade_mesh("tb", 0.37, tip, 0.16, 0.12, -38, -55, mat))
        band("shroud", x - 0.07, x + 0.07, tip + 0.012, tip + 0.012, 0.03, steel, part, arc=CUT)

    nozzle = module("nozzle", 146, (4.5, 0, 0))
    revolve("plug", [(2.65, 0.001), (3.85, 0.001), (3.1, 0.3), (2.65, 0.42)], dark, nozzle)
    band("exhaust", 2.62, 3.55, 0.94, 0.70, 0.04, titanium, nozzle, arc=CUT)

    fan = module("fan", 132, (-6.0, 0, 0), 48, spin=1.0)
    revolve("fan hub", [(-2.42, 0.14), (-2.08, 0.14), (-2.08, 0.46), (-2.42, 0.40)], titanium, fan)
    blade_row(fan, -2.27, 22, blade_mesh("fb", 0.40, 1.52, 0.34, 0.46, 22, 62, titanium, sweep=0.06))
    revolve("spinner", [(-3.05, 0.001), (-2.42, 0.001), (-2.42, 0.40), (-2.62, 0.31), (-2.86, 0.18)], dark, fan)
    spiral = [polar(-3.04 + 0.6 * t, 0.012 + 0.39 * math.sin(t * math.pi / 2) ** 0.8, t * 7.5) for t in [i / 24 for i in range(25)]]
    pipe(fan, spiral, 0.016, paint)

    # casings arrive from above and behind
    core = module("core casing", 150, (0, 5.0, 1.0))
    band("compressor case", -1.9, 0.34, 0.97, 0.66, 0.035, titanium, core, arc=CUT)
    band("combustor case", 0.34, 1.22, 0.86, 0.86, 0.04, steel, core, arc=CUT)
    band("turbine case", 1.22, 2.62, 0.78, 0.93, 0.04, titanium, core, arc=CUT)
    for x, r in ((-1.9, 0.99), (-0.75, 0.86), (0.34, 0.90), (1.22, 0.90), (2.62, 0.97)):
        band("flange", x - 0.035, x + 0.035, r - 0.04, r - 0.04, 0.09, steel, core, arc=CUT)
        bolts(core, x, r + 0.025, 30, dark)

    plumbing = module("plumbing", 172, (0, 2.5, 3.5))
    for i in range(11):
        angle = CUT[0] + (CUT[1] - CUT[0]) * (i + 0.5) / 11
        x0, x1 = random.uniform(-1.6, -0.5), random.uniform(0.8, 2.2)
        pipe(plumbing, [polar(x0, 0.99, angle), polar(x0 + 0.3, 1.10, angle),
                        polar((x0 + x1) / 2, 1.08, angle + random.uniform(-0.12, 0.12)),
                        polar(x1, 1.08, angle), polar(x1 + 0.2, 0.93, angle)],
             random.choice((0.018, 0.028, 0.038)), random.choice((copper, steel, blue)))

    fan_case = module("fan case", 162, (-2.0, 4.5, 2.0))
    band("fan case", -2.62, -1.98, 1.56, 1.56, 0.07, dark, fan_case, arc=CUT)
    for x in (-2.62, -1.98):
        band("fan flange", x - 0.04, x + 0.04, 1.6, 1.6, 0.08, steel, fan_case, arc=CUT)
        bolts(fan_case, x, 1.66, 44, titanium)

    nacelle = module("nacelle", 180, (-3.5, 3.5, 3.5), 46)
    revolve("inlet lip", [(-3.02, 1.60), (-3.10, 1.72), (-3.00, 1.86), (-2.66, 1.93), (-2.66, 1.66)], steel, nacelle, arc=CUT)
    revolve("cowl", [(-2.66, 1.66), (-2.66, 1.93), (-1.6, 1.95), (-0.5, 1.80), (-0.5, 1.74), (-1.6, 1.68)], paint, nacelle, arc=CUT)
    band("accent", -2.40, -2.24, 1.94, 1.95, 0.012, blue, nacelle, arc=CUT)
    for i in range(9):
        angle = CUT[0] + (CUT[1] - CUT[0]) * (i + 0.5) / 9
        pipe(nacelle, [polar(-1.75, 0.96, angle), polar(-1.7, 1.66, angle)], 0.028, titanium)


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 4


def pose(frame, camera):
    spin = max(frame - 190, 0)
    spin_angle = 0.0045 * spin * spin  # the rotor accelerates after assembly
    for empty, start, duration, offset, speed in PARTS:
        progress = ease((frame - start) / duration)
        empty.location = Vector((0, 0, AXIS_Z)) + offset * (1 - progress)
        empty.rotation_euler.x = speed * spin_angle
        hidden = frame < start
        for child in empty.children:
            child.hide_render = hidden
    t = (frame - 1) / (FRAMES - 1)
    smooth = t * t * (3 - 2 * t)
    azimuth = math.radians(-132 + 62 * smooth)  # front three-quarter to side
    distance = 15.5 - 1.6 * math.sin(math.pi * smooth) - 0.8 * smooth
    target = Vector((0.05, 0, AXIS_Z))
    camera.location = target + Vector((distance * math.cos(azimuth), distance * math.sin(azimuth), 1.9 - 0.7 * smooth))
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()


def light(name, location, color, energy, size):
    data = bpy.data.lights.new(name, "AREA")
    data.color, data.energy, data.size = color, energy, size
    obj = link(name, data)
    obj.location = location
    obj.rotation_euler = (Vector((0, 0, AXIS_Z)) - obj.location).to_track_quat("-Z", "Y").to_euler()


def build_studio(scene):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    bpy.ops.mesh.primitive_plane_add(size=120)
    bpy.context.object.data.materials.append(metal("floor", (0.012, 0.015, 0.022), 0.3, 0.4))
    world = bpy.data.worlds.new("hangar")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.012, 0.018, 0.03, 1.0)
    light("key", (-4, -6, 7), (1.0, 0.93, 0.84), 900, 4)
    light("softbox", (1, -3, 8), (0.9, 0.95, 1.0), 500, 7)
    light("rim blue", (5, 5, 4), (0.15, 0.45, 1.0), 1200, 2)
    light("rim warm", (-6, 4, 3), (1.0, 0.5, 0.2), 500, 2)
    light("front fill", (-8, -2, 2.5), (0.65, 0.75, 1.0), 220, 3)
    light("inside fill", (1.5, -8, 2.0), (1.0, 0.96, 0.9), 350, 5)
    data = bpy.data.cameras.new("camera")
    data.lens = 58
    camera = link("camera", data)
    scene.camera = camera
    return camera


def main():
    config_path, output_dir, mode = sys.argv[sys.argv.index("--") + 1:]
    config = json.loads(Path(config_path).read_text(encoding="utf-8"))
    production, cycles = config["production"], config["render"]["cycles"]
    scene = bpy.context.scene
    camera = build_studio(scene)
    build_engine()

    scene.render.engine = production["render_engine"]
    enable_gpu(scene, cycles["device"])
    preview = mode == "preview"
    scene.cycles.samples = 48 if preview else 160
    scene.cycles.use_denoising = cycles["use_denoising"]
    scene.cycles.max_bounces = 6
    scene.cycles.sample_clamp_indirect = 4.0
    scene.render.use_persistent_data = True
    scene.render.resolution_x = production["resolution"]["width"]
    scene.render.resolution_y = production["resolution"]["height"]
    scene.render.resolution_percentage = 50 if preview else 100
    scene.view_settings.view_transform = "AgX"
    scene.render.image_settings.file_format = "PNG"

    frames = [60, 120, 175, 240] if preview else range(1, FRAMES + 1)
    for index, frame in enumerate(frames, 1):
        pose(frame, camera)
        scene.frame_set(frame)
        scene.render.filepath = str(Path(output_dir) / f"frame_{index:04d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"FRAME {index}/{len(frames)} done", flush=True)


main()
