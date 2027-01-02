"""Procedural meshes shared by characters and environments."""
import math

import bpy
from mathutils import Vector, noise

from . import look


def obj_from(name, verts, faces, mat, outline=0.0, smooth=True):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.update()
    mesh.materials.append(mat)
    if smooth:
        for polygon in mesh.polygons:
            polygon.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if outline:
        look.add_outline(obj, outline)
    return obj


def rings(name, path, mat, sides=20, outline=0.0, smooth=True):
    """Loft circles along a list of (point, radius); the axis follows the path."""
    verts, faces = [], []
    points = [Vector(p) for p, _ in path]
    axis = (points[-1] - points[0]).normalized()
    helper = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
    u = axis.cross(helper).normalized()
    v = axis.cross(u).normalized()
    for (_, radius), point in zip(path, points):
        for j in range(sides):
            a = math.tau * j / sides
            verts.append(point + (u * math.cos(a) + v * math.sin(a)) * radius)
    for i in range(len(path) - 1):
        for j in range(sides):
            a, b = i * sides, (i + 1) * sides
            faces.append((a + j, a + (j + 1) % sides, b + (j + 1) % sides, b + j))
    return obj_from(name, verts, faces, mat, outline, smooth)


def capsule(name, a, b, r0, r1, mat, outline=0.0, sides=20):
    a, b = Vector(a), Vector(b)
    axis = (b - a).normalized()
    path = []
    for k in range(6, 0, -1):
        t = k / 6 * math.pi / 2
        path.append((a - axis * r0 * math.sin(t), max(r0 * math.cos(t), 1e-4)))
    path += [(a, r0), (b, r1)]
    for k in range(1, 7):
        t = k / 6 * math.pi / 2
        path.append((b + axis * r1 * math.sin(t), max(r1 * math.cos(t), 1e-4)))
    return rings(name, path, mat, sides, outline)


def ellipsoid(name, center, radii, mat, outline=0.0, sides=32, stacks=20, bumpy=0.0, seed=0):
    center = Vector(center)
    verts, faces = [], []
    for i in range(stacks + 1):
        phi = -math.pi / 2 + math.pi * i / stacks
        for j in range(sides):
            theta = math.tau * j / sides
            d = Vector((math.cos(phi) * math.cos(theta), math.cos(phi) * math.sin(theta), math.sin(phi)))
            k = 1.0 + bumpy * noise.noise(d * 2.3 + Vector((seed, seed, seed)))
            verts.append(center + Vector((d.x * radii[0], d.y * radii[1], d.z * radii[2])) * k)
    for i in range(stacks):
        for j in range(sides):
            a, b = i * sides, (i + 1) * sides
            faces.append((a + j, a + (j + 1) % sides, b + (j + 1) % sides, b + j))
    return obj_from(name, verts, faces, mat, outline)


def box(name, center, size, mat, outline=0.0):
    cx, cy, cz = center
    x, y, z = (s / 2 for s in size)
    verts = [(cx + i * x, cy + j * y, cz + k * z) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return obj_from(name, verts, faces, mat, outline, smooth=False)
