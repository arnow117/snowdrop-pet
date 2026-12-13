"""Procedural materials for the snow diorama.

All shading is node based and image free. Colour gradients are driven by
object space coordinates so that hair can blend from blue to cream across
the body without any painted texture.
"""

from __future__ import annotations

import math
from typing import Sequence

import bpy

Vec3 = tuple[float, float, float]


def set_input(node: bpy.types.Node, name: str, value) -> bool:
    """Set a node input if the socket exists, ignoring renames safely."""
    socket = node.inputs.get(name)
    if socket is None:
        return False
    socket.default_value = value
    return True


def new_material(name: str) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    return material


def principled(
    name: str,
    color: Vec3,
    roughness: float = 0.5,
    metallic: float = 0.0,
    **extra,
) -> bpy.types.Material:
    """A plain Principled surface."""
    material = new_material(name)
    shader = material.node_tree.nodes["Principled BSDF"]
    set_input(shader, "Base Color", (*color, 1.0))
    set_input(shader, "Roughness", roughness)
    set_input(shader, "Metallic", metallic)
    for key, value in extra.items():
        set_input(shader, key.replace("_", " ").title().replace("Ior", "IOR"), value)
    material.diffuse_color = (*color, 1.0)
    material.roughness = roughness
    material.metallic = metallic
    return material


def emission_material(
    name: str, color: Vec3, strength: float = 4.0
) -> tuple[bpy.types.Material, bpy.types.Node]:
    """A pure emitter; returns the material and its strength socket."""
    material = new_material(name)
    tree = material.node_tree
    tree.nodes.clear()
    emitter = tree.nodes.new("ShaderNodeEmission")
    emitter.inputs["Color"].default_value = (*color, 1.0)
    emitter.inputs["Strength"].default_value = strength
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(emitter.outputs["Emission"], output.inputs["Surface"])
    return material, emitter.inputs["Strength"]


# --- hair -----------------------------------------------------------------


def _position_mask(
    tree: bpy.types.NodeTree,
    coord: bpy.types.NodeSocket,
    specs: Sequence[tuple[str, float, float]],
) -> bpy.types.NodeSocket:
    """Multiply smoothstep ramps taken along several coordinate axes.

    ``specs`` holds ``(axis, from_min, from_max)`` triples; each ramp runs
    from 0 at ``from_min`` to 1 at ``from_max`` and the ramps are combined
    with a product.
    """
    separate = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(coord, separate.inputs["Vector"])
    socket = None
    for axis, from_min, from_max in specs:
        remap = tree.nodes.new("ShaderNodeMapRange")
        remap.interpolation_type = "SMOOTHSTEP"
        remap.clamp = True
        remap.inputs["From Min"].default_value = from_min
        remap.inputs["From Max"].default_value = from_max
        remap.inputs["To Min"].default_value = 0.0
        remap.inputs["To Max"].default_value = 1.0
        tree.links.new(separate.outputs[axis], remap.inputs["Value"])
        if socket is None:
            socket = remap.outputs["Result"]
            continue
        multiply = tree.nodes.new("ShaderNodeMath")
        multiply.operation = "MULTIPLY"
        tree.links.new(socket, multiply.inputs[0])
        tree.links.new(remap.outputs["Result"], multiply.inputs[1])
        socket = multiply.outputs["Value"]
    return socket


def _world_position(tree: bpy.types.NodeTree) -> bpy.types.NodeSocket:
    """World space position socket, shared by skin and hair shaders.

    Using world space keeps the cream face patch in the same place on the
    solid mesh and on the strands that grow over it.
    """
    geometry = tree.nodes.new("ShaderNodeNewGeometry")
    return geometry.outputs["Position"]


def _gradient_colour(
    tree: bpy.types.NodeTree,
    gradient: Sequence[tuple[Vec3, Sequence[tuple[str, float, float]]]],
) -> bpy.types.NodeSocket:
    """Blend the gradient colours into a single colour socket."""
    base = gradient[0][0]
    coord = _world_position(tree)
    socket: bpy.types.NodeSocket | None = None
    for color, specs in gradient[1:]:
        mask = _position_mask(tree, coord, specs)
        mix = tree.nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MIX"
        mix.inputs["Color1"].default_value = (*base, 1.0)
        mix.inputs["Color2"].default_value = (*color, 1.0)
        tree.links.new(mask, mix.inputs["Fac"])
        socket = mix.outputs["Color"]
        base = color
    if socket is None:
        mix = tree.nodes.new("ShaderNodeMixRGB")
        mix.inputs["Color1"].default_value = (*base, 1.0)
        mix.inputs["Color2"].default_value = (*base, 1.0)
        socket = mix.outputs["Color"]
    return socket


def hair_material(
    name: str,
    tint: Vec3,
    gradient: Sequence[tuple[Vec3, Sequence[tuple[str, float, float]]]] | None = None,
    roughness: float = 0.42,
    radial_roughness: float = 0.55,
) -> bpy.types.Material:
    """Principled hair, optionally blending two colours across the body.

    ``gradient`` is a list of ``(colour, axis_specs)`` pairs; the first entry
    is the base colour and the last one wins where its mask is strongest.
    """
    material = new_material(name)
    tree = material.node_tree
    tree.nodes.clear()
    shader = tree.nodes.new("ShaderNodeBsdfHairPrincipled")
    shader.parametrization = "COLOR"
    set_input(shader, "Roughness", roughness)
    set_input(shader, "Radial Roughness", radial_roughness)
    set_input(shader, "IOR", 1.45)
    set_input(shader, "Coat", 0.12)
    set_input(shader, "Coat Roughness", 0.25)

    color_socket = shader.inputs["Color"]
    if gradient:
        tree.links.new(_gradient_colour(tree, gradient), color_socket)
    else:
        color_socket.default_value = (*tint, 1.0)

    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    material.diffuse_color = (*tint, 1.0)
    return material


def substrate_material(
    name: str,
    gradient: Sequence[tuple[Vec3, Sequence[tuple[str, float, float]]]],
    roughness: float = 0.74,
    sheen: float = 0.4,
) -> bpy.types.Material:
    """A matte plush skin for the solid meshes underneath the hair.

    The hair curves carry the Principled Hair shader; the body itself only
    needs to read as soft matte fur wherever a strand does not cover it.
    """
    material = new_material(name)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]
    tree.links.new(_gradient_colour(tree, gradient), shader.inputs["Base Color"])
    set_input(shader, "Roughness", roughness)
    set_input(shader, "Sheen Weight", sheen)
    set_input(shader, "Sheen Roughness", 0.45)
    set_input(shader, "Specular IOR Level", 0.22)
    set_input(shader, "Subsurface Weight", 0.08)
    set_input(shader, "Subsurface Scale", 0.02)
    material.diffuse_color = (*gradient[0][0], 1.0)
    return material


# --- wood -----------------------------------------------------------------


def wood_material(name: str) -> bpy.types.Material:
    """Deep warm wood with stretched grain running along the board."""
    material = new_material(name)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]

    coord = tree.nodes.new("ShaderNodeTexCoord")
    mapping = tree.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (0.16, 2.6, 2.6)
    tree.links.new(coord.outputs["Object"], mapping.inputs["Vector"])

    grain = tree.nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 5.5
    grain.inputs["Detail"].default_value = 12.0
    grain.inputs["Roughness"].default_value = 0.62
    grain.inputs["Distortion"].default_value = 0.4
    tree.links.new(mapping.outputs["Vector"], grain.inputs["Vector"])

    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.34
    ramp.color_ramp.elements[0].color = (0.045, 0.018, 0.008, 1.0)
    ramp.color_ramp.elements[1].position = 0.68
    ramp.color_ramp.elements[1].color = (0.235, 0.118, 0.052, 1.0)
    mid = ramp.color_ramp.elements.new(0.52)
    mid.color = (0.115, 0.052, 0.022, 1.0)
    tree.links.new(grain.outputs["Fac"], ramp.inputs["Fac"])

    blotch = tree.nodes.new("ShaderNodeTexNoise")
    blotch.inputs["Scale"].default_value = 1.3
    blotch.inputs["Detail"].default_value = 4.0
    tree.links.new(mapping.outputs["Vector"], blotch.inputs["Vector"])

    tone = tree.nodes.new("ShaderNodeMixRGB")
    tone.blend_type = "MULTIPLY"
    tone.inputs["Fac"].default_value = 0.35
    tree.links.new(ramp.outputs["Color"], tone.inputs["Color1"])
    tree.links.new(blotch.outputs["Color"], tone.inputs["Color2"])
    tree.links.new(tone.outputs["Color"], shader.inputs["Base Color"])

    rough = tree.nodes.new("ShaderNodeMapRange")
    rough.inputs["From Min"].default_value = 0.25
    rough.inputs["From Max"].default_value = 0.75
    rough.inputs["To Min"].default_value = 0.52
    rough.inputs["To Max"].default_value = 0.24
    tree.links.new(grain.outputs["Fac"], rough.inputs["Value"])
    tree.links.new(rough.outputs["Result"], shader.inputs["Roughness"])

    fine = tree.nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 140.0
    fine.inputs["Detail"].default_value = 6.0
    tree.links.new(mapping.outputs["Vector"], fine.inputs["Vector"])

    bump_grain = tree.nodes.new("ShaderNodeBump")
    bump_grain.inputs["Strength"].default_value = 0.22
    bump_grain.inputs["Distance"].default_value = 0.004
    tree.links.new(grain.outputs["Fac"], bump_grain.inputs["Height"])

    bump_fine = tree.nodes.new("ShaderNodeBump")
    bump_fine.inputs["Strength"].default_value = 0.10
    bump_fine.inputs["Distance"].default_value = 0.0015
    tree.links.new(fine.outputs["Fac"], bump_fine.inputs["Height"])
    tree.links.new(bump_grain.outputs["Normal"], bump_fine.inputs["Normal"])
    tree.links.new(bump_fine.outputs["Normal"], shader.inputs["Normal"])

    set_input(shader, "Specular IOR Level", 0.45)
    material.diffuse_color = (0.14, 0.062, 0.026, 1.0)
    return material


# --- rainbow ball ---------------------------------------------------------


def rainbow_material(name: str, bands: int = 7) -> tuple[bpy.types.Material, bpy.types.NodeSocket]:
    """Diagonal saturated bands with a lacquered clear coat.

    The band ramp also drives the emission colour, so the ball can glow in
    its own stripes for the wishing frame.
    """
    material = new_material(name)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]

    coord = tree.nodes.new("ShaderNodeTexCoord")
    dot = tree.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = (0.62, 0.0, 0.78)
    tree.links.new(coord.outputs["Object"], dot.inputs[0])

    scale = tree.nodes.new("ShaderNodeMath")
    scale.operation = "MULTIPLY"
    scale.inputs[1].default_value = 2.35
    tree.links.new(dot.outputs["Value"], scale.inputs[0])

    offset = tree.nodes.new("ShaderNodeMath")
    offset.operation = "ADD"
    offset.inputs[1].default_value = 0.62
    tree.links.new(scale.outputs["Value"], offset.inputs[0])

    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    palette = [
        (0.92, 0.16, 0.26, 1.0),
        (1.00, 0.47, 0.09, 1.0),
        (1.00, 0.83, 0.12, 1.0),
        (0.30, 0.80, 0.32, 1.0),
        (0.11, 0.66, 0.86, 1.0),
        (0.45, 0.26, 0.82, 1.0),
        (0.88, 0.24, 0.58, 1.0),
    ]
    ramp.color_ramp.elements.remove(ramp.color_ramp.elements[1])
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = palette[0]
    for index, color in enumerate(palette[1:]):
        element = ramp.color_ramp.elements.new((index + 1) / len(palette))
        element.color = color
    tree.links.new(offset.outputs["Value"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    tree.links.new(ramp.outputs["Color"], shader.inputs["Emission Color"])

    set_input(shader, "Roughness", 0.13)
    set_input(shader, "Metallic", 0.04)
    set_input(shader, "Coat Weight", 1.0)
    set_input(shader, "Coat Roughness", 0.025)
    set_input(shader, "IOR", 1.48)
    strength = shader.inputs["Emission Strength"]
    strength.default_value = 0.0
    material.diffuse_color = palette[0]
    return material, strength


# --- night sky ------------------------------------------------------------


def night_sky_material(name: str) -> bpy.types.Material:
    """Deep indigo sky gradient scattered with small stars."""
    material = new_material(name)
    tree = material.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    emitter = tree.nodes.new("ShaderNodeEmission")
    tree.links.new(emitter.outputs["Emission"], output.inputs["Surface"])

    coord = tree.nodes.new("ShaderNodeTexCoord")
    separate = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(coord.outputs["Generated"], separate.inputs["Vector"])

    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.42
    ramp.color_ramp.elements[0].color = (0.0055, 0.0080, 0.0230, 1.0)
    ramp.color_ramp.elements[1].position = 0.95
    ramp.color_ramp.elements[1].color = (0.0150, 0.0230, 0.0560, 1.0)
    horizon = ramp.color_ramp.elements.new(0.60)
    horizon.color = (0.0090, 0.0145, 0.0400, 1.0)
    tree.links.new(separate.outputs["Z"], ramp.inputs["Fac"])

    def star_layer(scale: float, threshold: float) -> bpy.types.NodeSocket:
        voronoi = tree.nodes.new("ShaderNodeTexVoronoi")
        voronoi.feature = "F1"
        voronoi.distance = "EUCLIDEAN"
        voronoi.inputs["Scale"].default_value = scale
        tree.links.new(coord.outputs["Object"], voronoi.inputs["Vector"])
        mask = tree.nodes.new("ShaderNodeValToRGB")
        mask.color_ramp.interpolation = "CONSTANT"
        mask.color_ramp.elements[0].position = 0.0
        mask.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
        mask.color_ramp.elements[1].position = threshold
        mask.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
        tree.links.new(voronoi.outputs["Distance"], mask.inputs["Fac"])
        return mask.outputs["Color"]

    bright = star_layer(1.7, 0.032)
    faint = star_layer(4.6, 0.030)

    add_bright = tree.nodes.new("ShaderNodeMixRGB")
    add_bright.blend_type = "ADD"
    add_bright.inputs["Fac"].default_value = 1.0
    tree.links.new(ramp.outputs["Color"], add_bright.inputs["Color1"])
    tree.links.new(bright, add_bright.inputs["Color2"])

    add_faint = tree.nodes.new("ShaderNodeMixRGB")
    add_faint.blend_type = "MULTIPLY"
    add_faint.inputs["Fac"].default_value = 0.55
    tree.links.new(add_bright.outputs["Color"], add_faint.inputs["Color1"])
    tree.links.new(faint, add_faint.inputs["Color2"])

    scale_node = tree.nodes.new("ShaderNodeMixRGB")
    scale_node.blend_type = "MULTIPLY"
    scale_node.inputs["Fac"].default_value = 1.0
    tree.links.new(add_faint.outputs["Color"], scale_node.inputs["Color1"])
    scale_node.inputs["Color2"].default_value = (7.0, 7.0, 7.0, 1.0)
    tree.links.new(scale_node.outputs["Color"], emitter.inputs["Color"])
    emitter.inputs["Strength"].default_value = 1.0
    return material


# --- misc surfaces --------------------------------------------------------


def snow_material(name: str, color: Vec3 = (0.86, 0.90, 0.98)) -> bpy.types.Material:
    """Fresh snow: bright, slightly translucent, faintly blue in shadow."""
    material = principled(name, color, roughness=0.42)
    shader = material.node_tree.nodes["Principled BSDF"]
    set_input(shader, "Subsurface Weight", 0.22)
    set_input(shader, "Subsurface Scale", 0.05)
    set_input(shader, "Specular IOR Level", 0.35)
    return material


def ceramic_material(name: str, color: Vec3 = (0.86, 0.83, 0.77)) -> bpy.types.Material:
    """Glazed ceramic with a faint subsurface warmth."""
    material = principled(name, color, roughness=0.16)
    shader = material.node_tree.nodes["Principled BSDF"]
    set_input(shader, "Coat Weight", 0.6)
    set_input(shader, "Coat Roughness", 0.06)
    set_input(shader, "Subsurface Weight", 0.08)
    set_input(shader, "Subsurface Scale", 0.01)
    return material


def gold_material(
    name: str,
    color: Vec3 = (0.86, 0.66, 0.28),
    roughness: float = 0.22,
    metallic: float = 1.0,
) -> bpy.types.Material:
    """Polished brass for the star, baubles and lamp fittings."""
    material = principled(name, color, roughness=roughness, metallic=metallic)
    return material


def mountain_material(name: str, low: Vec3, high: Vec3, height_range: tuple[float, float]) -> bpy.types.Material:
    """Distant rock fading into haze, with a height driven gradient."""
    material = new_material(name)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]
    coord = tree.nodes.new("ShaderNodeTexCoord")
    separate = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(coord.outputs["Object"], separate.inputs["Vector"])
    remap = tree.nodes.new("ShaderNodeMapRange")
    remap.inputs["From Min"].default_value = height_range[0]
    remap.inputs["From Max"].default_value = height_range[1]
    tree.links.new(separate.outputs["Z"], remap.inputs["Value"])
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*low, 1.0)
    ramp.color_ramp.elements[1].color = (*high, 1.0)
    tree.links.new(remap.outputs["Result"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    # Distant ridges barely catch any light, so they carry a touch of their
    # own to stay readable against the night sky.
    tree.links.new(ramp.outputs["Color"], shader.inputs["Emission Color"])
    set_input(shader, "Emission Strength", 0.85)
    set_input(shader, "Roughness", 0.88)
    material.diffuse_color = (*high, 1.0)
    return material


def needle_material(name: str, color: Vec3, roughness: float = 0.52) -> bpy.types.Material:
    """Fir needles: saturated green with a little translucency."""
    material = principled(name, color, roughness=roughness)
    shader = material.node_tree.nodes["Principled BSDF"]
    set_input(shader, "Subsurface Weight", 0.25)
    set_input(shader, "Subsurface Scale", 0.01)
    return material


def glass_haze_material(name: str) -> bpy.types.Material:
    """A barely-there pane: mostly transparent with a faint sheen."""
    material = new_material(name)
    tree = material.node_tree
    tree.nodes.clear()
    transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
    glossy = tree.nodes.new("ShaderNodeBsdfGlossy")
    glossy.inputs["Roughness"].default_value = 0.06
    glossy.inputs["Color"].default_value = (0.75, 0.85, 1.0, 1.0)
    mix = tree.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = 0.055
    tree.links.new(transparent.outputs["BSDF"], mix.inputs[1])
    tree.links.new(glossy.outputs["BSDF"], mix.inputs[2])
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(mix.outputs["Shader"], output.inputs["Surface"])
    return material


def eye_material(name: str) -> bpy.types.Material:
    """Glossy obsidian eyes."""
    material = principled(name, (0.006, 0.008, 0.011), roughness=0.055)
    shader = material.node_tree.nodes["Principled BSDF"]
    set_input(shader, "Coat Weight", 1.0)
    set_input(shader, "Coat Roughness", 0.02)
    set_input(shader, "IOR", 1.52)
    return material


def scale(name: str, color: Vec3, roughness: float = 0.5) -> bpy.types.Material:
    """A soft matte skin surface for ears, paws and nose."""
    material = principled(name, color, roughness=roughness)
    shader = material.node_tree.nodes["Principled BSDF"]
    set_input(shader, "Subsurface Weight", 0.18)
    set_input(shader, "Subsurface Scale", 0.02)
    set_input(shader, "Subsurface Radius", (1.0, 0.45, 0.38))
    return material
