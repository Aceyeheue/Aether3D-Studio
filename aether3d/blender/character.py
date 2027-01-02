"""Hybrid 3D stickman: a real armature, skinned parts, a face and clothing."""
import math

import bpy
from mathutils import Matrix, Vector

from . import look, shapes

INK = 0.011
# bone: (parent, head, tail) for a 1.7 m character facing -Y
SKELETON = {
    "hips": (None, (0, 0, 0.74), (0, 0, 0.90)),
    "chest": ("hips", (0, 0, 0.90), (0, 0, 1.17)),
    "neck": ("chest", (0, 0, 1.17), (0, 0, 1.25)),
    "head": ("neck", (0, 0, 1.25), (0, 0, 1.70)),
}
for side, s in (("L", 1), ("R", -1)):
    SKELETON.update({
        f"upper_arm.{side}": ("chest", (0.12 * s, 0, 1.12), (0.25 * s, 0, 0.90)),
        f"forearm.{side}": (f"upper_arm.{side}", (0.25 * s, 0, 0.90), (0.34 * s, 0, 0.68)),
        f"hand.{side}": (f"forearm.{side}", (0.34 * s, 0, 0.68), (0.37 * s, 0, 0.59)),
        f"thigh.{side}": ("hips", (0.09 * s, 0, 0.74), (0.11 * s, 0, 0.41)),
        f"shin.{side}": (f"thigh.{side}", (0.11 * s, 0, 0.41), (0.12 * s, 0, 0.08)),
        f"foot.{side}": (f"shin.{side}", (0.12 * s, 0, 0.08), (0.12 * s, -0.13, 0.05)),
    })


def build_armature(name):
    data = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for bone_name, (parent, head, tail) in SKELETON.items():
        bone = data.edit_bones.new(bone_name)
        bone.head, bone.tail = head, tail
        if parent:
            bone.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def attach(obj, rig, bone):
    """Weight the whole part to one bone."""
    obj.parent = rig
    group = obj.vertex_groups.new(name=bone)
    group.add(range(len(obj.data.vertices)), 1.0, "REPLACE")
    modifier = obj.modifiers.new("rig", "ARMATURE")
    modifier.object = rig
    # the skeleton must deform the mesh before the outline hull is built
    obj.modifiers.move(len(obj.modifiers) - 1, 0)
    return obj


def build(spec):
    rig = build_armature(spec["name"])
    skin, tunic = look.toon(spec["skin"]), look.toon(spec["tunic"])
    scarf, boots = look.toon(spec["scarf"]), look.toon(spec["boots"])
    hair = look.toon(spec["hair"])
    white, black = look.glow((0.92, 0.92, 0.88)), look.glow((0.008, 0.005, 0.01))

    def part(obj, bone):
        return attach(obj, rig, bone)

    def limb(bone, r0, r1, mat):
        _, head, tail = SKELETON[bone]
        part(shapes.capsule(bone, head, tail, r0, r1, mat, INK), bone)

    for side, s in (("L", 1), ("R", -1)):
        limb(f"upper_arm.{side}", 0.048, 0.040, tunic)
        limb(f"forearm.{side}", 0.038, 0.032, skin)
        limb(f"thigh.{side}", 0.052, 0.042, look.toon((0.10, 0.07, 0.07)))
        limb(f"shin.{side}", 0.042, 0.036, look.toon((0.10, 0.07, 0.07)))
        part(shapes.ellipsoid("palm", (0.355 * s, 0, 0.63), (0.048, 0.035, 0.062), skin, INK), f"hand.{side}")
        part(shapes.capsule("boot", (0.12 * s, 0.01, 0.075), (0.12 * s, -0.12, 0.062), 0.068, 0.060, boots, INK), f"foot.{side}")
        part(shapes.capsule("cuff", (0.12 * s, 0, 0.17), (0.12 * s, 0, 0.09), 0.056, 0.062, boots, INK), f"shin.{side}")

    part(shapes.rings("tunic", [((0, 0, 0.66), 0.001), ((0, 0, 0.665), 0.185), ((0, 0, 0.78), 0.155),
                                ((0, 0, 0.90), 0.118), ((0, 0, 1.05), 0.140), ((0, 0, 1.15), 0.120),
                                ((0, 0, 1.19), 0.050)], tunic, 32, INK), "chest")
    part(shapes.rings("belt", [((0, 0, 0.855), 0.133), ((0, 0, 0.915), 0.126)], boots, 32, INK), "hips")
    part(shapes.box("buckle", (0, -0.133, 0.885), (0.06, 0.018, 0.045), look.toon((0.75, 0.45, 0.05))), "hips")
    part(shapes.capsule("neck", (0, 0, 1.15), (0, 0, 1.28), 0.045, 0.045, skin, INK), "neck")

    centre, radius = Vector((0, 0, 1.46)), 0.235
    part(shapes.ellipsoid("skull", centre, (radius, radius * 0.96, radius), skin, INK, 48, 32), "head")

    def on_face(x, z, lift=0.0):
        y = -math.sqrt(max(radius * radius - x * x - z * z, 0)) * 0.96 - lift
        return centre + Vector((x, y, z))

    for s in (1, -1):
        part(shapes.ellipsoid("eye", on_face(0.078 * s, 0.012), (0.048, 0.022, 0.062), white), "head")
        part(shapes.ellipsoid("pupil", on_face(0.072 * s, 0.006, 0.019), (0.025, 0.012, 0.033), black), "head")
        part(shapes.ellipsoid("glint", on_face(0.080 * s, 0.024, 0.030), (0.008, 0.005, 0.009), white), "head")
        part(shapes.capsule("brow", on_face(0.038 * s, 0.096, 0.012), on_face(0.120 * s, 0.108, 0.012),
                            0.012, 0.009, hair), "head")
    smile = [on_face(x, -0.098 + 7.0 * x * x, 0.006) for x in (-0.055, -0.028, 0.0, 0.028, 0.055)]
    for a, b in zip(smile, smile[1:]):
        part(shapes.capsule("mouth", a, b, 0.009, 0.009, black, sides=10), "head")

    extras = spec["accessories"]
    if "scarf" in extras:
        loop = [Vector((0.085 * math.cos(math.tau * i / 20), 0.085 * math.sin(math.tau * i / 20), 1.205)) for i in range(21)]
        for a, b in zip(loop, loop[1:]):
            part(shapes.capsule("scarf", a, b, 0.038, 0.038, scarf, INK, 12), "chest")
        tail = [(0.05, -0.11, 1.19), (0.09, -0.16, 1.07), (0.12, -0.17, 0.95), (0.16, -0.16, 0.86)]
        for i, (a, b) in enumerate(zip(tail, tail[1:])):
            part(shapes.capsule("scarf tail", a, b, 0.034 - i * 0.004, 0.030 - i * 0.004, scarf, INK, 12), "chest")
    if "satchel" in extras:
        leather = look.toon((0.23, 0.09, 0.025))
        part(shapes.box("satchel", (-0.20, -0.02, 0.76), (0.10, 0.17, 0.16), leather, INK), "hips")
        part(shapes.box("flap", (-0.205, -0.02, 0.825), (0.112, 0.18, 0.05), boots, INK), "hips")
        for a, b in (((0.09, -0.115, 1.14), (-0.04, -0.150, 1.00)), ((-0.04, -0.150, 1.00), (-0.18, -0.09, 0.83))):
            part(shapes.capsule("strap", a, b, 0.016, 0.016, leather, sides=10), "chest")
    if "hair" in extras:
        part(shapes.ellipsoid("hair", centre + Vector((0, 0.045, 0.075)), (0.238, 0.22, 0.19), hair, INK), "head")
        for i, x in enumerate((-0.09, -0.01, 0.07)):
            base = centre + Vector((x, -0.07, 0.205))
            part(shapes.capsule("tuft", base, base + Vector((0.07, -0.07, 0.085 - i * 0.012)),
                                0.050, 0.006, hair, INK, 14), "head")
    if "hat" in extras:
        straw = look.toon((0.72, 0.48, 0.12))
        part(shapes.rings("brim", [((0, 0, 1.615), 0.001), ((0, 0, 1.616), 0.33), ((0, 0, 1.640), 0.32),
                                   ((0, 0, 1.652), 0.001)], straw, 40, INK), "head")
        part(shapes.rings("crown", [((0, 0, 1.63), 0.175), ((0, 0, 1.73), 0.15), ((0, 0, 1.77), 0.09),
                                    ((0, 0, 1.78), 0.001)], straw, 40, INK), "head")
        part(shapes.rings("band", [((0, 0, 1.645), 0.178), ((0, 0, 1.675), 0.170)], scarf, 40), "head")

    scale = spec["height"] / 1.7
    rig.scale = (scale, scale, scale)
    return rig


def pose(rig, directions):
    """Aim bones (parents first) along directions given in the character's space."""
    for name in SKELETON:
        if name not in directions:
            continue
        bpy.context.view_layer.update()
        bone = rig.pose.bones[name]
        turn = (bone.tail - bone.head).rotation_difference(Vector(directions[name])).to_matrix().to_4x4()
        head = Matrix.Translation(bone.head)
        bone.matrix = head @ turn @ head.inverted() @ bone.matrix
    bpy.context.view_layer.update()
