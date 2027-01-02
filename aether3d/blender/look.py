"""Cel-shading materials and inverted-hull outlines for EEVEE and Cycles."""
import bpy

STYLE = {"engine": "eevee"}
_cache = {}


def reset(engine):
    STYLE["engine"] = engine
    _cache.clear()


def _new(name):
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    return mat, nodes, mat.node_tree.links, nodes.new("ShaderNodeOutputMaterial")


def toon(color):
    """Banded shading. EEVEE quantises real lighting; Cycles uses the Toon BSDF."""
    key = ("toon", tuple(color))
    if key in _cache:
        return _cache[key]
    mat, nodes, links, out = _new("toon")
    if STYLE["engine"] == "eevee":
        diffuse = nodes.new("ShaderNodeBsdfDiffuse")
        diffuse.inputs["Color"].default_value = (1, 1, 1, 1)
        to_rgb = nodes.new("ShaderNodeShaderToRGB")
        value = nodes.new("ShaderNodeRGBToBW")
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.interpolation = "CONSTANT"
        r, g, b = color
        elements = ramp.color_ramp.elements
        elements[0].position = 0.0
        elements[0].color = (r * 0.30, g * 0.32, b * 0.55, 1)   # cool shadow
        elements[1].position = 0.22
        elements[1].color = (r * 0.68, g * 0.62, b * 0.70, 1)   # half tone
        lit = elements.new(0.55)
        lit.color = (min(r * 1.20, 1), min(g * 1.05, 1), b * 0.90, 1)  # warm light
        emission = nodes.new("ShaderNodeEmission")
        links.new(diffuse.outputs[0], to_rgb.inputs[0])
        links.new(to_rgb.outputs[0], value.inputs[0])
        links.new(value.outputs[0], ramp.inputs[0])
        links.new(ramp.outputs[0], emission.inputs["Color"])
        links.new(emission.outputs[0], out.inputs["Surface"])
    else:
        shader = nodes.new("ShaderNodeBsdfToon")
        shader.inputs["Color"].default_value = (*color, 1)
        shader.inputs["Size"].default_value = 0.72
        shader.inputs["Smooth"].default_value = 0.04
        links.new(shader.outputs[0], out.inputs["Surface"])
    _cache[key] = mat
    return mat


def glow(color, strength=1.0):
    key = ("glow", tuple(color), strength)
    if key in _cache:
        return _cache[key]
    mat, nodes, links, out = _new("glow")
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (*color, 1)
    emission.inputs["Strength"].default_value = strength
    links.new(emission.outputs[0], out.inputs["Surface"])
    _cache[key] = mat
    return mat


def outline_material():
    """Visible only on back faces of the flipped hull, and only to the camera."""
    if "outline" in _cache:
        return _cache["outline"]
    mat, nodes, links, out = _new("outline")
    ink = nodes.new("ShaderNodeEmission")
    ink.inputs["Color"].default_value = (0.012, 0.006, 0.012, 1)
    clear = nodes.new("ShaderNodeBsdfTransparent")
    geometry = nodes.new("ShaderNodeNewGeometry")
    path = nodes.new("ShaderNodeLightPath")
    indirect = nodes.new("ShaderNodeMath")
    indirect.operation = "SUBTRACT"
    indirect.inputs[0].default_value = 1.0
    hide = nodes.new("ShaderNodeMath")
    hide.operation = "MAXIMUM"
    mix = nodes.new("ShaderNodeMixShader")
    links.new(path.outputs["Is Camera Ray"], indirect.inputs[1])
    links.new(geometry.outputs["Backfacing"], hide.inputs[0])
    links.new(indirect.outputs[0], hide.inputs[1])
    links.new(hide.outputs[0], mix.inputs[0])
    links.new(ink.outputs[0], mix.inputs[1])
    links.new(clear.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs["Surface"])
    _cache["outline"] = mat
    return mat


def add_outline(obj, width):
    obj.data.materials.append(outline_material())
    hull = obj.modifiers.new("outline", "SOLIDIFY")
    hull.thickness = width
    hull.offset = 1.0
    hull.use_flip_normals = True
    hull.use_rim = False
    hull.use_even_offset = True
    hull.material_offset = 1
