"""Materials for the embrace scene.

The character wears a photographic projection: the body mesh is unwrapped by
the camera that renders it, and the reference atlas is mapped through those
UVs, so the real short fur and the real face land on the surface.  The coat
over it is real hair, coloured from the same atlas.

The browser cannot read Blender's procedural nodes, so every material that
the browser needs is built here with plain image and attribute lookups that
translate into glTF.
"""

from __future__ import annotations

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


def _fibre_bump(
    tree: bpy.types.NodeTree,
    shader: bpy.types.Node,
    scale: float,
    strength: float,
    detail: float = 6.0,
) -> None:
    """A fine high frequency bump, the look of pressed fibres."""
    coord = tree.nodes.new("ShaderNodeTexCoord")
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = detail
    noise.inputs["Roughness"].default_value = 0.7
    tree.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.0016
    tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])


def _world_position(tree: bpy.types.NodeTree) -> bpy.types.NodeSocket:
    geometry = tree.nodes.new("ShaderNodeNewGeometry")
    return geometry.outputs["Position"]


def _two_tone_mask(tree: bpy.types.NodeTree) -> bpy.types.NodeSocket:
    """Where the cream side of the coat is.

    Taken from the plate: cream runs down the middle of the face and across
    the belly, while the crown and the outer sides of the head stay blue.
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

    front = ramp("Y", 0.10, -0.24)
    middle = ramp("X", 0.30, -0.30)
    crown = ramp("Z", 1.28, 1.50)

    head_blue = product(front, crown)
    middle_blue = product(product(front, middle), product(crown, ramp("Z", 0.0, 1.0)))
    total = tree.nodes.new("ShaderNodeMath")
    total.operation = "MAXIMUM"
    tree.links.new(head_blue, total.inputs[0])
    tree.links.new(middle_blue, total.inputs[1])
    clamp = tree.nodes.new("ShaderNodeClamp")
    tree.links.new(total.outputs["Value"], clamp.inputs["Value"])
    return clamp.outputs["Result"]


def photo_skin_material(
    name: str,
    image: bpy.types.Image,
    blue: Vec3,
    cream: Vec3,
    roughness: float = 0.92,
    texture_weight: float = 0.99,
    emission: float = 0.16,
) -> bpy.types.Material:
    """The flocked skin under the coat, carrying the photographic projection.

    The base colour comes from the reference atlas through the camera
    projected UVs, so the fine fur direction and the painted expression
    land where they were photographed.  The same texture is also fed into
    the emission at a low strength, which lifts the cream of the short
    pile out of the shadow the way the photograph does.

    Only the parts that carry projection UVs may use this: the body and
    the ears.  The arms and the curl have no UVs and would come out as a
    flat colour.
    """
    material = new_material(name)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]

    coord = tree.nodes.new("ShaderNodeTexCoord")
    texture = tree.nodes.new("ShaderNodeTexImage")
    texture.image = image
    texture.extension = "EXTEND"
    texture.interpolation = "Cubic"
    tree.links.new(coord.outputs["UV"], texture.inputs["Vector"])

    flat = tree.nodes.new("ShaderNodeMixRGB")
    flat.inputs["Color1"].default_value = (*blue, 1.0)
    flat.inputs["Color2"].default_value = (*cream, 1.0)
    tree.links.new(_two_tone_mask(tree), flat.inputs["Fac"])

    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.inputs["Fac"].default_value = texture_weight
    tree.links.new(flat.outputs["Color"], mix.inputs["Color1"])
    tree.links.new(texture.outputs["Color"], mix.inputs["Color2"])
    tree.links.new(mix.outputs["Color"], shader.inputs["Base Color"])
    if emission > 0.0:
        tree.links.new(mix.outputs["Color"], shader.inputs["Emission Color"])
        set_input(shader, "Emission Strength", emission)

    set_input(shader, "Roughness", roughness)
    set_input(shader, "Sheen Weight", 0.07)
    set_input(shader, "Sheen Roughness", 0.55)
    set_input(shader, "Specular IOR Level", 0.10)
    set_input(shader, "Subsurface Weight", 0.05)
    set_input(shader, "Subsurface Scale", 0.015)
    _fibre_bump(tree, shader, 340.0, 0.32, detail=8.0)
    material.diffuse_color = (*cream, 1.0)
    return material


def cream_skin_material(
    name: str,
    blue: Vec3,
    cream: Vec3,
    roughness: float = 0.90,
) -> bpy.types.Material:
    """A light cream coat with a little blue in it, for parts without UVs.

    The arms and the heart curl have no photographic projection, so they get
    this instead: the same two tone split as the rest of the animal, in the
    cream of the belly, so they do not read as a flat coloured shape.
    """
    material = new_material(name)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.inputs["Color1"].default_value = (*blue, 1.0)
    mix.inputs["Color2"].default_value = (*cream, 1.0)
    tree.links.new(_two_tone_mask(tree), mix.inputs["Fac"])
    tree.links.new(mix.outputs["Color"], shader.inputs["Base Color"])
    set_input(shader, "Roughness", roughness)
    set_input(shader, "Sheen Weight", 0.07)
    set_input(shader, "Sheen Roughness", 0.55)
    set_input(shader, "Specular IOR Level", 0.10)
    _fibre_bump(tree, shader, 340.0, 0.32, detail=8.0)
    material.diffuse_color = (*cream, 1.0)
    return material


def hair_material(
    name: str,
    blue: Vec3,
    cream: Vec3,
    attribute: str = "fur_tint",
) -> bpy.types.Material:
    """The coat.

    The colour comes from the ``fur_tint`` attribute the builder writes from
    the reference atlas, one value per strand.  A missing attribute returns
    a zero alpha, so the flat two tone colour is used instead and the coat
    never turns black.
    """
    material = new_material(name)
    tree = material.node_tree
    tree.nodes.clear()
    shader = tree.nodes.new("ShaderNodeBsdfHairPrincipled")
    shader.parametrization = "COLOR"
    set_input(shader, "Roughness", 0.52)
    set_input(shader, "Radial Roughness", 0.60)
    set_input(shader, "IOR", 1.42)
    set_input(shader, "Coat", 0.03)

    flat = tree.nodes.new("ShaderNodeMixRGB")
    flat.inputs["Color1"].default_value = (*blue, 1.0)
    flat.inputs["Color2"].default_value = (*cream, 1.0)
    tree.links.new(_two_tone_mask(tree), flat.inputs["Fac"])

    tint = tree.nodes.new("ShaderNodeAttribute")
    tint.attribute_name = attribute
    tint.attribute_type = "GEOMETRY"

    mix = tree.nodes.new("ShaderNodeMixRGB")
    tree.links.new(tint.outputs["Alpha"], mix.inputs["Fac"])
    tree.links.new(flat.outputs["Color"], mix.inputs["Color1"])
    tree.links.new(tint.outputs["Color"], mix.inputs["Color2"])
    tree.links.new(mix.outputs["Color"], shader.inputs["Color"])

    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    material.diffuse_color = (*cream, 1.0)
    return material


def flat_hair_material(name: str, colour: Vec3, roughness: float = 0.55) -> bpy.types.Material:
    """A coat of one colour, used for the curl and the ear edges."""
    material = new_material(name)
    tree = material.node_tree
    tree.nodes.clear()
    shader = tree.nodes.new("ShaderNodeBsdfHairPrincipled")
    shader.parametrization = "COLOR"
    set_input(shader, "Roughness", roughness)
    set_input(shader, "Radial Roughness", 0.62)
    set_input(shader, "IOR", 1.42)
    shader.inputs["Color"].default_value = (*colour, 1.0)
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    material.diffuse_color = (*colour, 1.0)
    return material


def plush_material(
    name: str,
    color: Vec3,
    roughness: float = 0.90,
    sheen: float = 0.55,
    bump_scale: float = 260.0,
    bump_strength: float = 0.30,
) -> bpy.types.Material:
    """Flocked velvet: matte, softly sheened, with a fibre scale bump."""
    material = principled(name, color, roughness=roughness)
    shader = material.node_tree.nodes["Principled BSDF"]
    set_input(shader, "Specular IOR Level", 0.12)
    set_input(shader, "Sheen Weight", sheen)
    set_input(shader, "Sheen Roughness", 0.55)
    set_input(shader, "Subsurface Weight", 0.10)
    set_input(shader, "Subsurface Scale", 0.018)
    set_input(shader, "Subsurface Radius", (1.0, 0.45, 0.38))
    _fibre_bump(material.node_tree, shader, bump_scale, bump_strength)
    material.diffuse_color = (*color, 1.0)
    return material


def eye_material(name: str) -> bpy.types.Material:
    """A wet black bead.

    Glossy, with a coat on top, so the catchlight reads as a wet surface
    rather than as a bright dot painted on a flat disc.
    """
    material = principled(name, (0.012, 0.009, 0.008), roughness=0.045)
    shader = material.node_tree.nodes["Principled BSDF"]
    set_input(shader, "Coat Weight", 0.85)
    set_input(shader, "Coat Roughness", 0.020)
    set_input(shader, "Specular IOR Level", 0.75)
    set_input(shader, "IOR", 1.50)
    material.diffuse_color = (0.02, 0.015, 0.013, 1.0)
    return material


def glint_material(name: str) -> bpy.types.Material:
    """The small bright window in the eye.

    A real reflection would depend on the lamp, so this is a small bright
    patch that always sits in the same place on the bead, which is what
    makes the eye look wet rather than printed.
    """
    material = new_material(name)
    tree = material.node_tree
    tree.nodes.clear()
    emitter = tree.nodes.new("ShaderNodeEmission")
    emitter.inputs["Color"].default_value = (1.0, 0.98, 0.94, 1.0)
    emitter.inputs["Strength"].default_value = 2.4
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(emitter.outputs["Emission"], output.inputs["Surface"])
    material.diffuse_color = (1.0, 0.98, 0.94, 1.0)
    return material


def pupil_material(name: str) -> bpy.types.Material:
    """The pupil that slides across the bead when the gaze moves."""
    material = principled(name, (0.006, 0.004, 0.004), roughness=0.16)
    shader = material.node_tree.nodes["Principled BSDF"]
    set_input(shader, "Specular IOR Level", 0.45)
    material.diffuse_color = (0.008, 0.005, 0.005, 1.0)
    return material


def ball_material(name: str, image: bpy.types.Image) -> bpy.types.Material:
    """The glossy striped ball.

    The stripes come from a texture generated on the ball's own spherical
    coordinates, so the same file carries them into the browser.
    """
    material = new_material(name)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]
    coord = tree.nodes.new("ShaderNodeTexCoord")
    texture = tree.nodes.new("ShaderNodeTexImage")
    texture.image = image
    texture.extension = "EXTEND"
    texture.interpolation = "Cubic"
    tree.links.new(coord.outputs["UV"], texture.inputs["Vector"])
    tree.links.new(texture.outputs["Color"], shader.inputs["Base Color"])
    set_input(shader, "Roughness", 0.14)
    set_input(shader, "Metallic", 0.03)
    set_input(shader, "Coat Weight", 1.0)
    set_input(shader, "Coat Roughness", 0.030)
    set_input(shader, "IOR", 1.48)
    set_input(shader, "Specular IOR Level", 0.6)
    material.diffuse_color = (0.9, 0.2, 0.3, 1.0)
    return material


def whisker_material(name: str) -> bpy.types.Material:
    """A fine, slightly lustrous cord."""
    material = principled(name, (0.94, 0.93, 0.90), roughness=0.42)
    shader = material.node_tree.nodes["Principled BSDF"]
    set_input(shader, "Specular IOR Level", 0.35)
    material.diffuse_color = (0.94, 0.93, 0.90, 1.0)
    return material
