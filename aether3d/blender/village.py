"""A corner of a village at sunset, generated from a fixed seed."""
import math
import random

import bpy
from mathutils import Vector

from . import look, shapes

INK = 0.018


def house(x, y, width, depth, height, wall, roof):
    shapes.box("walls", (x, y, height / 2), (width, depth, height), look.toon(wall), INK)
    w, d, rise = width / 2 + 0.25, depth / 2 + 0.25, width * 0.38
    verts = [(x - w, y - d, height), (x + w, y - d, height), (x, y - d, height + rise),
             (x - w, y + d, height), (x + w, y + d, height), (x, y + d, height + rise)]
    faces = [(0, 1, 2), (3, 5, 4), (0, 2, 5, 3), (1, 4, 5, 2), (0, 3, 4, 1)]
    shapes.obj_from("roof", verts, faces, look.toon(roof), INK, smooth=False)
    front = y - depth / 2
    wood = look.toon((0.14, 0.055, 0.02))
    shapes.box("chimney", (x + width * 0.25, y, height + rise * 0.75), (0.32, 0.32, 0.8), look.toon((0.25, 0.10, 0.07)), INK)
    shapes.box("door", (x - width * 0.18, front - 0.03, 0.62), (0.62, 0.08, 1.24), wood, INK)
    shapes.ellipsoid("knob", (x - width * 0.18 + 0.2, front - 0.09, 0.62), (0.03, 0.03, 0.03), look.toon((0.8, 0.5, 0.05)))
    for wx, wz in ((x + width * 0.24, 1.0), (x, height - 0.05 + rise * 0.28)):
        shapes.box("frame", (wx, front - 0.03, wz), (0.62, 0.07, 0.58), wood, INK)
        shapes.box("pane", (wx, front - 0.075, wz), (0.48, 0.02, 0.44), look.glow((1.0, 0.55, 0.12), 1.6))
        shapes.box("bar", (wx, front - 0.09, wz), (0.035, 0.02, 0.44), wood)
        shapes.box("bar", (wx, front - 0.09, wz), (0.48, 0.02, 0.035), wood)


def tree(rng, x, y, scale):
    shapes.capsule("trunk", (x, y, 0), (x + rng.uniform(-0.1, 0.1), y, 1.5 * scale),
                   0.17 * scale, 0.10 * scale, look.toon((0.16, 0.07, 0.03)), INK)
    greens = ((0.07, 0.20, 0.05), (0.13, 0.28, 0.05), (0.24, 0.30, 0.04))
    for _ in range(7):
        centre = (x + rng.uniform(-0.6, 0.6) * scale, y + rng.uniform(-0.4, 0.4) * scale,
                  (1.85 + rng.uniform(-0.3, 0.7)) * scale)
        r = rng.uniform(0.45, 0.7) * scale
        shapes.ellipsoid("leaves", centre, (r, r, r * 0.9), look.toon(rng.choice(greens)), INK,
                         28, 18, bumpy=0.22, seed=rng.randint(0, 99))


def ground(rng):
    grass = look.toon((0.17, 0.27, 0.055))
    shapes.box("ground near", (0, -9.2, -0.25), (80, 22, 0.5), grass)
    shapes.box("ground far", (0, 24.0, -0.25), (80, 41, 0.5), grass)
    shapes.box("stream bed", (0, 2.65, -0.55), (80, 1.9, 0.5), look.toon((0.10, 0.08, 0.05)))
    shapes.box("water", (0, 2.65, -0.16), (80, 1.9, 0.04), look.toon((0.05, 0.25, 0.42)))
    for _ in range(90):
        shapes.box("ripple", (rng.uniform(-14, 14), rng.uniform(1.9, 3.4), -0.135),
                   (rng.uniform(0.15, 0.7), 0.025, 0.004), look.glow((0.95, 0.62, 0.42), 0.8))
    for i in range(420):
        x, y = rng.gauss(0, 0.55), rng.uniform(-5.5, 8.0)
        if 1.6 < y < 3.7:
            continue
        r = rng.uniform(0.07, 0.17)
        stone = rng.choice(((0.36, 0.25, 0.17), (0.30, 0.21, 0.15), (0.43, 0.31, 0.20)))
        shapes.ellipsoid("stone", (x + 0.25 * math.sin(y), y, 0.0), (r, r * 0.8, 0.028), look.toon(stone), 0.006, 12, 6)
    wood = look.toon((0.22, 0.10, 0.035))
    for i in range(9):
        shapes.box("plank", (0.15, 1.7 + i * 0.237, 0.04), (1.5, 0.21, 0.08), wood, INK)
    for x in (-0.6, 0.9):
        for y in (1.7, 3.6):
            shapes.box("post", (x, y, 0.35), (0.11, 0.11, 0.7), wood, INK)
        shapes.box("rail", (x, 2.65, 0.66), (0.07, 2.0, 0.07), wood, INK)
    tuft = bpy.data.meshes.new("tuft")
    verts, faces = [], []
    for k in range(5):
        a = math.tau * k / 5
        base = len(verts)
        cx, cy = 0.05 * math.cos(a), 0.05 * math.sin(a)
        verts += [(cx - 0.014, cy, 0), (cx + 0.014, cy, 0), (cx * 1.9, cy * 1.9, 0.13 + 0.03 * (k % 3))]
        faces.append((base, base + 1, base + 2))
    tuft.from_pydata(verts, [], faces)
    tuft.materials.append(look.toon((0.22, 0.36, 0.05)))
    for _ in range(2600):
        x, y = rng.uniform(-11, 11), rng.uniform(-6, 12)
        if abs(x - 0.25 * math.sin(y)) < 1.0 or 1.55 < y < 3.75:
            continue
        obj = bpy.data.objects.new("grass", tuft)
        bpy.context.collection.objects.link(obj)
        obj.location = (x, y, 0)
        obj.rotation_euler.z = rng.uniform(0, math.tau)
        s = rng.uniform(0.6, 1.5)
        obj.scale = (s, s, s)
    petals = ((0.85, 0.08, 0.12), (0.9, 0.7, 0.05), (0.75, 0.75, 0.85), (0.4, 0.12, 0.65))
    for _ in range(260):
        x, y = rng.uniform(-9, 9), rng.uniform(-5, 10)
        if abs(x - 0.25 * math.sin(y)) < 1.1 or 1.55 < y < 3.75:
            continue
        shapes.ellipsoid("flower", (x, y, 0.11), (0.04, 0.04, 0.03), look.toon(rng.choice(petals)), 0, 8, 6)


def mountains(rng):
    for distance, colour, height in ((40, (0.20, 0.09, 0.20), 9), (33, (0.11, 0.07, 0.17), 6)):
        x = -38.0
        while x < 38:
            w, h = rng.uniform(6, 11), rng.uniform(0.55, 1.0) * height
            verts = [(x - w, distance, -0.5), (x + rng.uniform(-1.5, 1.5), distance, h), (x + w, distance, -0.5)]
            shapes.obj_from("mountain", verts, [(0, 2, 1)], look.glow(colour), smooth=False)
            x += w * 0.9
            distance += 0.05


def lamp(x, y):
    iron = look.toon((0.05, 0.045, 0.06))
    shapes.capsule("pole", (x, y, 0), (x, y, 1.75), 0.05, 0.035, iron, INK)
    shapes.box("lantern", (x, y, 1.93), (0.22, 0.22, 0.28), look.glow((1.0, 0.6, 0.15), 2.5), 0.02)
    shapes.box("cap", (x, y, 2.11), (0.32, 0.32, 0.07), iron, INK)
    data = bpy.data.lights.new("lantern light", "POINT")
    data.color, data.energy, data.shadow_soft_size = (1.0, 0.55, 0.18), 60, 0.1
    light = bpy.data.objects.new("lantern light", data)
    bpy.context.collection.objects.link(light)
    light.location = (x, y - 0.35, 1.93)


def sky(scene):
    world = bpy.data.worlds.new("sunset")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    nodes.clear()
    coord = nodes.new("ShaderNodeTexCoord")
    split = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    elements = ramp.color_ramp.elements
    elements[0].position, elements[0].color = 0.0, (1.0, 0.50, 0.18, 1)
    elements[1].position, elements[1].color = 0.55, (0.025, 0.05, 0.20, 1)
    for position, colour in ((0.10, (0.95, 0.30, 0.20, 1)), (0.25, (0.33, 0.14, 0.34, 1))):
        elements.new(position).color = colour
    seen = nodes.new("ShaderNodeBackground")
    ambient = nodes.new("ShaderNodeBackground")
    ambient.inputs["Color"].default_value = (0.22, 0.20, 0.42, 1)
    ambient.inputs["Strength"].default_value = 0.45
    path = nodes.new("ShaderNodeLightPath")
    mix = nodes.new("ShaderNodeMixShader")
    out = nodes.new("ShaderNodeOutputWorld")
    links.new(coord.outputs["Generated"], split.inputs[0])
    links.new(split.outputs["Z"], ramp.inputs[0])
    links.new(ramp.outputs[0], seen.inputs["Color"])
    links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    links.new(ambient.outputs[0], mix.inputs[1])
    links.new(seen.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs["Surface"])


def sun():
    data = bpy.data.lights.new("sun", "SUN")
    data.color, data.energy, data.angle = (1.0, 0.72, 0.45), 3.6, math.radians(2)
    obj = bpy.data.objects.new("sun", data)
    bpy.context.collection.objects.link(obj)
    obj.rotation_euler = Vector((0.55, 0.65, -0.52)).to_track_quat("-Z", "Y").to_euler()


def build(scene):
    rng = random.Random(21)
    sky(scene)
    sun()
    ground(rng)
    mountains(rng)
    house(-4.3, 6.4, 3.0, 2.6, 2.1, (0.72, 0.55, 0.34), (0.40, 0.07, 0.045))
    house(3.9, 7.0, 3.3, 2.8, 2.3, (0.48, 0.36, 0.52), (0.07, 0.13, 0.25))
    house(-0.9, 12.5, 2.8, 2.4, 2.0, (0.74, 0.40, 0.24), (0.20, 0.06, 0.09))
    house(7.8, 11.0, 2.8, 2.4, 2.0, (0.70, 0.62, 0.40), (0.38, 0.12, 0.04))
    house(-8.6, 11.5, 2.8, 2.4, 2.1, (0.38, 0.48, 0.44), (0.30, 0.08, 0.05))
    for x, y, s in ((-6.8, 4.6, 1.35), (6.4, 4.4, 1.25), (1.6, 10.5, 1.2), (-3.0, 10.0, 1.1),
                    (10.5, 8.0, 1.5), (-11.0, 7.5, 1.6), (5.6, 15.0, 1.6), (-5.5, 16.0, 1.7)):
        tree(rng, x, y, s)
    for x in [-5.6 + i * 0.55 for i in range(8)] + [1.9 + i * 0.55 for i in range(8)]:
        shapes.box("picket", (x, 4.35, 0.32), (0.09, 0.07, 0.64), look.toon((0.55, 0.36, 0.20)), 0.012)
    for x in (-3.65, 3.85):
        shapes.box("rail", (x, 4.39, 0.40), (4.0, 0.05, 0.07), look.toon((0.55, 0.36, 0.20)), 0.012)
    lamp(-1.75, 1.05)
