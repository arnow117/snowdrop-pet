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
    try:
        socket.default_value = value
    except (TypeError, AttributeError):
        print(f"SKIP_SOCKET {name} on {node.name}", flush=True)
        return False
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
    roughness: float = 0.56,
    radial_roughness: float = 0.62,
) -> bpy.types.Material:
    """Principled hair, optionally blending two colours across the body.

    ``gradient`` is a list of ``(colour, axis_specs)`` pairs; the first entry
    is the base colour and the last one wins where its mask is strongest.
    The roughness is deliberately high and the coat almost off, which is
    what stops the coat reading as a slick synthetic fibre.
    """
    material = new_material(name)
    tree = material.node_tree
    tree.nodes.clear()
    shader = tree.nodes.new("ShaderNodeBsdfHairPrincipled")
    shader.parametrization = "COLOR"
    set_input(shader, "Roughness", roughness)
    set_input(shader, "Radial Roughness", radial_roughness)
    set_input(shader, "IOR", 1.42)
    set_input(shader, "Coat", 0.03)
    set_input(shader, "Coat Roughness", 0.30)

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
    roughness: float = 0.90,
    sheen: float = 0.55,
    bump_scale: float = 320.0,
    bump_strength: float = 0.45,
) -> bpy.types.Material:
    """The flocked skin underneath the hair.

    It has to carry the same colour gradient as the coat, otherwise every
    place the strands thin out shows bare blue substrate under a cream
    coat, which is exactly what gave the belly away as a bare sphere.
    """
    material = new_material(name)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]
    tree.links.new(_gradient_colour(tree, gradient), shader.inputs["Base Color"])
    set_input(shader, "Roughness", roughness)
    set_input(shader, "Sheen Weight", sheen)
    set_input(shader, "Sheen Roughness", 0.55)
    set_input(shader, "Specular IOR Level", 0.12)
    set_input(shader, "Subsurface Weight", 0.06)
    set_input(shader, "Subsurface Scale", 0.015)
    _fibre_bump(tree, shader, bump_scale, bump_strength, detail=8.0)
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
    ramp.color_ramp.elements[0].color = (0.038, 0.013, 0.005, 1.0)
    ramp.color_ramp.elements[1].position = 0.68
    ramp.color_ramp.elements[1].color = (0.225, 0.098, 0.030, 1.0)
    mid = ramp.color_ramp.elements.new(0.52)
    mid.color = (0.105, 0.040, 0.013, 1.0)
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
    rough.inputs["To Min"].default_value = 0.70
    rough.inputs["To Max"].default_value = 0.44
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


def _rainbow_ramp(tree: bpy.types.NodeTree, center: Vec3) -> bpy.types.NodeSocket:
    """Build the diagonal band ramp and return its colour socket.

    The bands are laid out in world space around the ball's own centre.
    Using the ball's object space for the surface and world space for the
    fuzz put the two on different stripes, which is what turned the ball
    into a speckle of mixed colours.
    """
    geometry = tree.nodes.new("ShaderNodeNewGeometry")
    offset = tree.nodes.new("ShaderNodeVectorMath")
    offset.operation = "SUBTRACT"
    offset.inputs[1].default_value = center
    tree.links.new(geometry.outputs["Position"], offset.inputs[0])

    dot = tree.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = (0.62, 0.0, 0.78)
    tree.links.new(offset.outputs["Vector"], dot.inputs[0])

    scale = tree.nodes.new("ShaderNodeMath")
    scale.operation = "MULTIPLY"
    scale.inputs[1].default_value = 2.35
    tree.links.new(dot.outputs["Value"], scale.inputs[0])

    bias = tree.nodes.new("ShaderNodeMath")
    bias.operation = "ADD"
    bias.inputs[1].default_value = 0.62
    tree.links.new(scale.outputs["Value"], bias.inputs[0])

    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    palette = [
        (0.94, 0.13, 0.24, 1.0),
        (1.00, 0.44, 0.06, 1.0),
        (1.00, 0.84, 0.10, 1.0),
        (0.26, 0.82, 0.28, 1.0),
        (0.07, 0.62, 0.90, 1.0),
        (0.46, 0.22, 0.86, 1.0),
        (0.92, 0.20, 0.56, 1.0),
    ]
    ramp.color_ramp.elements.remove(ramp.color_ramp.elements[1])
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = palette[0]
    for index, color in enumerate(palette[1:]):
        element = ramp.color_ramp.elements.new((index + 1) / len(palette))
        element.color = color
    tree.links.new(bias.outputs["Value"], ramp.inputs["Fac"])
    return ramp.outputs["Color"]


def _yarn_bump(tree: bpy.types.NodeTree, shader: bpy.types.Node, center: Vec3) -> None:
    """Fine wound yarn ridges running along each colour stripe.

    The yarn lies across the band gradient, so the line coordinate is the
    component of the position perpendicular to the stripe direction.
    """
    geometry = tree.nodes.new("ShaderNodeNewGeometry")
    offset = tree.nodes.new("ShaderNodeVectorMath")
    offset.operation = "SUBTRACT"
    offset.inputs[1].default_value = center
    tree.links.new(geometry.outputs["Position"], offset.inputs[0])

    dot = tree.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = (-0.78, 0.0, 0.62)
    tree.links.new(offset.outputs["Vector"], dot.inputs[0])

    frequency = tree.nodes.new("ShaderNodeMath")
    frequency.operation = "MULTIPLY"
    frequency.inputs[1].default_value = 58.0
    tree.links.new(dot.outputs["Value"], frequency.inputs[0])

    fract = tree.nodes.new("ShaderNodeMath")
    fract.operation = "FRACT"
    tree.links.new(frequency.outputs["Value"], fract.inputs[0])

    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.40
    bump.inputs["Distance"].default_value = 0.0018
    tree.links.new(fract.outputs["Value"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])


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
    """Deep indigo night sky.

    Edition 1 scattered procedural stars across the dome, but at a macro
    aperture those stars smear into large soft discs that read as dirt on
    the lens. The sky is now a clean, almost black gradient that leaves the
    top of the frame free for overlaid text.
    """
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
    ramp.color_ramp.elements[0].position = 0.40
    ramp.color_ramp.elements[0].color = (0.0055, 0.0082, 0.0210, 1.0)
    ramp.color_ramp.elements[1].position = 0.95
    ramp.color_ramp.elements[1].color = (0.0215, 0.0315, 0.0690, 1.0)
    horizon = ramp.color_ramp.elements.new(0.62)
    horizon.color = (0.0160, 0.0240, 0.0520, 1.0)
    tree.links.new(separate.outputs["Z"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], emitter.inputs["Color"])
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
    """A black glass bead.

    The bead is glossy but not a mirror ball: a faint warm bounce at the
    bottom of the sphere keeps it from reading as a flat black disc, and
    the highlight comes from a rectangular source so the reflection is a
    window shape rather than a round dot.
    """
    material = principled(name, (0.006, 0.008, 0.011), roughness=0.085)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]
    set_input(shader, "Coat Weight", 0.35)
    set_input(shader, "Coat Roughness", 0.045)
    set_input(shader, "IOR", 1.25)
    set_input(shader, "Specular IOR Level", 0.25)
    coord = tree.nodes.new("ShaderNodeTexCoord")
    separate = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(coord.outputs["Generated"], separate.inputs["Vector"])
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.30
    ramp.color_ramp.elements[0].color = (0.0025, 0.0030, 0.0045, 1.0)
    ramp.color_ramp.elements[1].position = 0.95
    ramp.color_ramp.elements[1].color = (0.022, 0.016, 0.012, 1.0)
    tree.links.new(separate.outputs["Z"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    return material


def scale(name: str, color: Vec3, roughness: float = 0.5) -> bpy.types.Material:
    """A soft matte skin surface for ears, paws and nose."""
    material = principled(name, color, roughness=roughness)
    shader = material.node_tree.nodes["Principled BSDF"]
    set_input(shader, "Subsurface Weight", 0.18)
    set_input(shader, "Subsurface Scale", 0.02)
    set_input(shader, "Subsurface Radius", (1.0, 0.45, 0.38))
    return material


# --- edition 2: fabric, thread and felt ----------------------------------


def _fibre_bump(
    tree: bpy.types.NodeTree,
    shader: bpy.types.Node,
    scale: float,
    strength: float,
    detail: float = 6.0,
    distortion: float = 0.0,
) -> None:
    """A fine high frequency bump, the look of pressed fibres or weave."""
    coord = tree.nodes.new("ShaderNodeTexCoord")
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = detail
    noise.inputs["Roughness"].default_value = 0.7
    noise.inputs["Distortion"].default_value = distortion
    tree.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.0016
    tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])


def plush_material(
    name: str,
    color: Vec3,
    roughness: float = 0.90,
    sheen: float = 0.55,
    bump_scale: float = 260.0,
    bump_strength: float = 0.30,
) -> bpy.types.Material:
    """Flocked velvet: matte, softly sheened, with a fibre scale bump.

    Skin parts on the plush toy used to read as bare pink plastic. A high
    roughness plus a strong sheen and a fine bump is what makes flocked
    fabric look like fabric.
    """
    material = principled(name, color, roughness=roughness)
    shader = material.node_tree.nodes["Principled BSDF"]
    set_input(shader, "Specular IOR Level", 0.12)
    set_input(shader, "Sheen Weight", sheen)
    set_input(shader, "Sheen Roughness", 0.55)
    set_input(shader, "Subsurface Weight", 0.06)
    set_input(shader, "Subsurface Scale", 0.015)
    _fibre_bump(material.node_tree, shader, bump_scale, bump_strength)
    material.diffuse_color = (*color, 1.0)
    return material


def thread_material(name: str, color: Vec3, roughness: float = 0.55) -> bpy.types.Material:
    """Embroidered thread: a thin, slightly lustrous cord."""
    material = principled(name, color, roughness=roughness)
    shader = material.node_tree.nodes["Principled BSDF"]
    set_input(shader, "Specular IOR Level", 0.35)
    set_input(shader, "Sheen Weight", 0.35)
    _fibre_bump(material.node_tree, shader, 700.0, 0.45, detail=3.0, distortion=1.6)
    material.diffuse_color = (*color, 1.0)
    return material


def rainbow_felt_material(
    name: str, center: Vec3
) -> tuple[bpy.types.Material, bpy.types.NodeSocket]:
    """A knitted ball: matte wool, diagonal stripes, a faint inner glow."""
    material = new_material(name)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]
    bands = _rainbow_ramp(tree, center)
    tree.links.new(bands, shader.inputs["Base Color"])
    tree.links.new(bands, shader.inputs["Emission Color"])
    set_input(shader, "Roughness", 0.80)
    set_input(shader, "Specular IOR Level", 0.10)
    set_input(shader, "Sheen Weight", 0.45)
    set_input(shader, "Sheen Roughness", 0.65)
    strength = shader.inputs["Emission Strength"]
    strength.default_value = 0.0
    _yarn_bump(tree, shader, center)
    return material, strength


def rainbow_hair_material(name: str, center: Vec3) -> bpy.types.Material:
    """The fuzz that grows over the knitted ball, in the same stripes."""
    material = new_material(name)
    tree = material.node_tree
    tree.nodes.clear()
    shader = tree.nodes.new("ShaderNodeBsdfHairPrincipled")
    shader.parametrization = "COLOR"
    set_input(shader, "Roughness", 0.58)
    set_input(shader, "Radial Roughness", 0.62)
    set_input(shader, "IOR", 1.42)
    tree.links.new(_rainbow_ramp(tree, center), shader.inputs["Color"])
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    return material


def speckled_glaze_material(
    name: str, color: Vec3 = (0.84, 0.80, 0.73), speckle: Vec3 = (0.30, 0.22, 0.18)
) -> bpy.types.Material:
    """Glazed ceramic with a fine speckle and a slightly uneven surface."""
    material = principled(name, color, roughness=0.14)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]
    set_input(shader, "Coat Weight", 0.45)
    set_input(shader, "Coat Roughness", 0.10)

    coord = tree.nodes.new("ShaderNodeTexCoord")
    spots = tree.nodes.new("ShaderNodeTexNoise")
    spots.inputs["Scale"].default_value = 340.0
    spots.inputs["Detail"].default_value = 2.0
    spots.inputs["Roughness"].default_value = 0.4
    tree.links.new(coord.outputs["Object"], spots.inputs["Vector"])
    mask = tree.nodes.new("ShaderNodeValToRGB")
    mask.color_ramp.interpolation = "CONSTANT"
    mask.color_ramp.elements[0].position = 0.0
    mask.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    mask.color_ramp.elements[1].position = 0.62
    mask.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    tree.links.new(spots.outputs["Fac"], mask.inputs["Fac"])
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.inputs["Color1"].default_value = (*color, 1.0)
    mix.inputs["Color2"].default_value = (*speckle, 1.0)
    tree.links.new(mask.outputs["Color"], mix.inputs["Fac"])
    tree.links.new(mix.outputs["Color"], shader.inputs["Base Color"])
    _fibre_bump(tree, shader, 120.0, 0.10, detail=4.0)
    return material


def woven_material(name: str, color: Vec3 = (0.42, 0.33, 0.24)) -> bpy.types.Material:
    """A braided coaster: two crossed fibre directions make the weave."""
    material = principled(name, color, roughness=0.82)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]
    set_input(shader, "Sheen Weight", 0.4)

    coord = tree.nodes.new("ShaderNodeTexCoord")
    waves = []
    for direction in ("X", "Y"):
        wave = tree.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.bands_direction = direction
        wave.wave_profile = "SIN"
        wave.inputs["Scale"].default_value = 26.0
        wave.inputs["Distortion"].default_value = 1.2
        tree.links.new(coord.outputs["Object"], wave.inputs["Vector"])
        waves.append(wave)
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "ADD"
    mix.inputs["Fac"].default_value = 1.0
    tree.links.new(waves[0].outputs["Fac"], mix.inputs["Color1"])
    tree.links.new(waves[1].outputs["Fac"], mix.inputs["Color2"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.004
    tree.links.new(mix.outputs["Color"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return material


def fir_material(name: str, color: Vec3) -> bpy.types.Material:
    """A distant fir: cold, dark and self lit so it survives the blur.

    The trees outside are many metres away and receive almost no light
    from inside the room, so they carry their own faint emission. Without
    it they vanish and the window reads as an empty black void.
    """
    material = principled(name, color, roughness=0.90)
    shader = material.node_tree.nodes["Principled BSDF"]
    set_input(shader, "Emission Color", (*color, 1.0))
    set_input(shader, "Emission Strength", 0.30)
    set_input(shader, "Specular IOR Level", 0.05)
    return material


def _two_tone_mask(tree: bpy.types.NodeTree) -> bpy.types.NodeSocket:
    """Where the cream side of the hamster is.

    Taken from the user's frame: cream runs down the viewer's left of the
    face and across the belly and the muzzle, while the crown, the
    viewer's right and the back stay sky blue.
    """
    geometry = tree.nodes.new("ShaderNodeNewGeometry")
    separate = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(geometry.outputs["Position"], separate.inputs["Vector"])

    def ramp(axis: str, from_min: float, from_max: float) -> bpy.types.NodeSocket:
        node = tree.nodes.new("ShaderNodeMapRange")
        node.interpolation_type = "SMOOTHSTEP"
        node.clamp = True
        node.inputs["From Min"].default_value = from_min
        node.inputs["From Max"].default_value = from_max
        tree.links.new(separate.outputs[axis], node.inputs["Value"])
        return node.outputs["Result"]

    def product(a: bpy.types.NodeSocket, b: bpy.types.NodeSocket) -> bpy.types.NodeSocket:
        node = tree.nodes.new("ShaderNodeMath")
        node.operation = "MULTIPLY"
        tree.links.new(a, node.inputs[0])
        tree.links.new(b, node.inputs[1])
        return node.outputs["Value"]

    def maximum(a: bpy.types.NodeSocket, b: bpy.types.NodeSocket) -> bpy.types.NodeSocket:
        node = tree.nodes.new("ShaderNodeMath")
        node.operation = "MAXIMUM"
        tree.links.new(a, node.inputs[0])
        tree.links.new(b, node.inputs[1])
        return node.outputs["Value"]

    front = ramp("Y", 0.30, -0.10)
    left = ramp("X", 0.12, -0.22)
    belly = ramp("Z", 1.00, 0.56)

    absolute = tree.nodes.new("ShaderNodeMath")
    absolute.operation = "ABSOLUTE"
    tree.links.new(separate.outputs["X"], absolute.inputs[0])
    muzzle_x = tree.nodes.new("ShaderNodeMapRange")
    muzzle_x.interpolation_type = "SMOOTHSTEP"
    muzzle_x.clamp = True
    muzzle_x.inputs["From Min"].default_value = 0.30
    muzzle_x.inputs["From Max"].default_value = 0.15
    tree.links.new(absolute.outputs["Value"], muzzle_x.inputs["Value"])
    muzzle_z = ramp("Z", 1.34, 1.00)
    muzzle_y = ramp("Y", -0.05, -0.42)
    muzzle = product(product(muzzle_x.outputs["Result"], muzzle_z), muzzle_y)

    face_sum = tree.nodes.new("ShaderNodeMath")
    face_sum.operation = "ADD"
    tree.links.new(left, face_sum.inputs[0])
    tree.links.new(muzzle, face_sum.inputs[1])
    face = tree.nodes.new("ShaderNodeClamp")
    tree.links.new(face_sum.outputs["Value"], face.inputs["Value"])
    head = product(front, face.outputs["Result"])
    belly_part = product(front, belly)
    total = tree.nodes.new("ShaderNodeMath")
    total.operation = "ADD"
    tree.links.new(head, total.inputs[0])
    tree.links.new(belly_part, total.inputs[1])
    clamp = tree.nodes.new("ShaderNodeClamp")
    tree.links.new(total.outputs["Value"], clamp.inputs["Value"])
    return clamp.outputs["Result"]


def plush_two_tone(
    name: str,
    blue: Vec3,
    cream: Vec3,
    roughness: float = 0.92,
    sheen: float = 0.55,
) -> bpy.types.Material:
    """The matte skin underneath the coat, in the two tone split."""
    material = new_material(name)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.inputs["Color1"].default_value = (*blue, 1.0)
    mix.inputs["Color2"].default_value = (*cream, 1.0)
    tree.links.new(_two_tone_mask(tree), mix.inputs["Fac"])
    tree.links.new(mix.outputs["Color"], shader.inputs["Base Color"])
    set_input(shader, "Roughness", roughness)
    set_input(shader, "Sheen Weight", sheen)
    set_input(shader, "Sheen Roughness", 0.55)
    set_input(shader, "Specular IOR Level", 0.12)
    _fibre_bump(tree, shader, 340.0, 0.45, detail=8.0)
    material.diffuse_color = (*blue, 1.0)
    return material


def hair_two_tone(name: str, blue: Vec3, cream: Vec3) -> bpy.types.Material:
    """The coat, in the same two tone split as the skin."""
    material = new_material(name)
    tree = material.node_tree
    tree.nodes.clear()
    shader = tree.nodes.new("ShaderNodeBsdfHairPrincipled")
    shader.parametrization = "COLOR"
    set_input(shader, "Roughness", 0.55)
    set_input(shader, "Radial Roughness", 0.60)
    set_input(shader, "IOR", 1.42)
    set_input(shader, "Coat", 0.03)
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.inputs["Color1"].default_value = (*blue, 1.0)
    mix.inputs["Color2"].default_value = (*cream, 1.0)
    tree.links.new(_two_tone_mask(tree), mix.inputs["Fac"])
    tree.links.new(mix.outputs["Color"], shader.inputs["Color"])
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    material.diffuse_color = (*blue, 1.0)
    return material


def glass_material(name: str, color: Vec3 = (0.84, 0.90, 0.96)) -> bpy.types.Material:
    """Clear glass for the wind chime."""
    material = new_material(name)
    tree = material.node_tree
    tree.nodes.clear()
    transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
    glossy = tree.nodes.new("ShaderNodeBsdfGlass")
    glossy.inputs["Color"].default_value = (*color, 1.0)
    glossy.inputs["Roughness"].default_value = 0.04
    glossy.inputs["IOR"].default_value = 1.48
    mix = tree.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = 0.82
    tree.links.new(glossy.outputs["BSDF"], mix.inputs[1])
    tree.links.new(transparent.outputs["BSDF"], mix.inputs[2])
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(mix.outputs["Shader"], output.inputs["Surface"])
    return material


def rainbow_ball_material(
    name: str, center: Vec3
) -> tuple[bpy.types.Material, bpy.types.NodeSocket]:
    """The glossy rainbow ball: diagonal bands running low left to high right."""
    material = new_material(name)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]

    coord = tree.nodes.new("ShaderNodeTexCoord")
    offset = tree.nodes.new("ShaderNodeVectorMath")
    offset.operation = "SUBTRACT"
    offset.inputs[1].default_value = (0.5, 0.5, 0.5)
    tree.links.new(coord.outputs["Generated"], offset.inputs[0])

    dot = tree.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = (0.707, 0.0, -0.707)
    tree.links.new(offset.outputs["Vector"], dot.inputs[0])

    bias = tree.nodes.new("ShaderNodeMath")
    bias.operation = "ADD"
    bias.inputs[1].default_value = 0.5
    tree.links.new(dot.outputs["Value"], bias.inputs[0])

    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    palette = [
        (0.800, 0.010, 0.035, 1.0),
        (1.000, 0.250, 0.007, 1.0),
        (1.000, 0.700, 0.000, 1.0),
        (0.060, 0.550, 0.010, 1.0),
        (0.015, 0.200, 0.850, 1.0),
        (0.350, 0.025, 0.480, 1.0),
    ]
    ramp.color_ramp.elements.remove(ramp.color_ramp.elements[1])
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = palette[0]
    for index, color in enumerate(palette[1:]):
        element = ramp.color_ramp.elements.new((index + 1) / len(palette))
        element.color = color
    tree.links.new(bias.outputs["Value"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    tree.links.new(ramp.outputs["Color"], shader.inputs["Emission Color"])
    set_input(shader, "Roughness", 0.10)
    set_input(shader, "Coat Weight", 1.0)
    set_input(shader, "Coat Roughness", 0.03)
    set_input(shader, "Specular IOR Level", 0.6)
    strength = shader.inputs["Emission Strength"]
    strength.default_value = 0.0
    material.diffuse_color = palette[0]
    return material, strength


def _blush_mask(tree: bpy.types.NodeTree) -> bpy.types.NodeSocket:
    """Soft pink on the cheeks."""
    geometry = tree.nodes.new("ShaderNodeNewGeometry")
    result = None
    for centre in ((0.330, -0.440, 1.030), (-0.330, -0.440, 1.030)):
        offset = tree.nodes.new("ShaderNodeVectorMath")
        offset.operation = "SUBTRACT"
        offset.inputs[1].default_value = centre
        tree.links.new(geometry.outputs["Position"], offset.inputs[0])
        scale = tree.nodes.new("ShaderNodeVectorMath")
        scale.operation = "DIVIDE"
        scale.inputs[1].default_value = (0.150, 0.135, 0.105)
        tree.links.new(offset.outputs["Vector"], scale.inputs[0])
        length = tree.nodes.new("ShaderNodeVectorMath")
        length.operation = "LENGTH"
        tree.links.new(scale.outputs["Vector"], length.inputs[0])
        remap = tree.nodes.new("ShaderNodeMapRange")
        remap.interpolation_type = "SMOOTHSTEP"
        remap.clamp = True
        remap.inputs["From Min"].default_value = 0.25
        remap.inputs["From Max"].default_value = 1.05
        remap.inputs["To Min"].default_value = 0.55
        remap.inputs["To Max"].default_value = 0.0
        tree.links.new(length.outputs["Value"], remap.inputs["Value"])
        if result is None:
            result = remap.outputs["Result"]
        else:
            maximum = tree.nodes.new("ShaderNodeMath")
            maximum.operation = "MAXIMUM"
            tree.links.new(result, maximum.inputs[0])
            tree.links.new(remap.outputs["Result"], maximum.inputs[1])
            result = maximum.outputs["Value"]
    return result


def plush_hamster_material(
    name: str,
    blue: Vec3,
    cream: Vec3,
    pink: Vec3,
    roughness: float = 0.92,
) -> bpy.types.Material:
    """The two tone plush skin with a deliberate blush on the cheeks."""
    material = new_material(name)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]

    base = tree.nodes.new("ShaderNodeMixRGB")
    base.inputs["Color1"].default_value = (*blue, 1.0)
    base.inputs["Color2"].default_value = (*cream, 1.0)
    tree.links.new(_two_tone_mask(tree), base.inputs["Fac"])

    blush = tree.nodes.new("ShaderNodeMixRGB")
    blush.inputs["Color2"].default_value = (*pink, 1.0)
    tree.links.new(base.outputs["Color"], blush.inputs["Color1"])
    tree.links.new(_blush_mask(tree), blush.inputs["Fac"])
    tree.links.new(blush.outputs["Color"], shader.inputs["Base Color"])

    set_input(shader, "Roughness", roughness)
    set_input(shader, "Sheen Weight", 0.55)
    set_input(shader, "Sheen Roughness", 0.55)
    set_input(shader, "Specular IOR Level", 0.12)
    _fibre_bump(tree, shader, 340.0, 0.45, detail=8.0)
    material.diffuse_color = (*blue, 1.0)
    return material


def hair_hamster_material(
    name: str, blue: Vec3, cream: Vec3, pink: Vec3
) -> bpy.types.Material:
    """The coat, in the same two tone split with the same blush."""
    material = new_material(name)
    tree = material.node_tree
    tree.nodes.clear()
    shader = tree.nodes.new("ShaderNodeBsdfHairPrincipled")
    shader.parametrization = "COLOR"
    set_input(shader, "Roughness", 0.55)
    set_input(shader, "Radial Roughness", 0.60)
    set_input(shader, "IOR", 1.42)
    base = tree.nodes.new("ShaderNodeMixRGB")
    base.inputs["Color1"].default_value = (*blue, 1.0)
    base.inputs["Color2"].default_value = (*cream, 1.0)
    tree.links.new(_two_tone_mask(tree), base.inputs["Fac"])
    blush = tree.nodes.new("ShaderNodeMixRGB")
    blush.inputs["Color2"].default_value = (*pink, 1.0)
    tree.links.new(base.outputs["Color"], blush.inputs["Color1"])
    tree.links.new(_blush_mask(tree), blush.inputs["Fac"])
    tree.links.new(blush.outputs["Color"], shader.inputs["Color"])
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    material.diffuse_color = (*blue, 1.0)
    return material
