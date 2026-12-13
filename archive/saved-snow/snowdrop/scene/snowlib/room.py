"""The snowdrop room: a fully procedural, self contained diorama interior.

``build_room()`` builds the whole static room in a single call: the shell,
the four pane window onto a spring garden, the shelf of miniature books,
the woven basket and the bedding on the left, the glass wind chime and the
feeding corner on the right, and the toys on the floor.

The module is deliberately self contained.  It uses nothing but ``bpy``,
``mathutils`` and the Python standard library, it reads no external
resource and no image texture, and it builds every mesh and every material
from scratch, so the resulting ``.blend`` stays small and reproducible.

Conventions
-----------
* Z is up and the top of the floor is ``z = 0``.
* The room is a box: back wall at ``y = 1.20``, side walls at
  ``x = +/- 1.58``, ceiling at ``z = 2.18``, floor running forward to
  ``y = -7.50`` so the side walls also cover the camera arc.
* Everything created here lives in one new collection (``room_diorama``)
  with a sub collection per category, and every object is prefixed
  ``room_`` so the room can be managed as a set.
* Nothing outside that collection is created, changed or deleted: no
  lights, no camera, no scene settings, no other object's material.
"""

from __future__ import annotations

import math
import random
from typing import Sequence

import bpy
from mathutils import Matrix, Quaternion, Vector

TAU = math.tau
Vec3 = tuple[float, float, float]

# --- room dimensions ------------------------------------------------------
ROOM_HALF_WIDTH = 1.58
ROOM_BACK_Y = 1.20
ROOM_FRONT_Y = -7.50
ROOM_HEIGHT = 2.18
WALL_THICKNESS = 0.12
FLOOR_THICKNESS = 0.12

# --- the window opening ----------------------------------------------------
WINDOW_WIDTH = 1.09
WINDOW_BOTTOM = 1.18
WINDOW_TOP = 1.98
WINDOW_HALF = WINDOW_WIDTH / 2.0

# --- key prop placement (|x| stays inside 0.78 .. 1.28) ---------------------
SHELF_POS = (-1.14, 1.115, 1.37)
BASKET_POS = (-1.06, 0.62, 0.0)
PILLOW_STACK_POS = (-1.16, 0.21, 0.0)
BED_POS = (-1.00, -0.34, 0.0)
TABLE_POS = (1.05, 0.52, 0.0)
BOWL_POS = (0.92, 0.52, 0.276)
PLANT_POS = (1.24, 0.22, 0.0)
CHIME_POS = (0.94, 0.26, 2.14)
MARBLE_POS = (-1.16, -0.80, 0.055)
BALL_A_POS = (1.00, -0.12, 0.078)
BALL_B_POS = (1.19, -0.38, 0.070)
NUT_POS = (1.25, -0.62, 0.030)


# =============================================================================
# mesh plumbing
# =============================================================================
class _MeshBuilder:
    """Accumulates many small parts into a single mesh object.

    A basket alone is a hundred pieces; keeping them in one mesh keeps the
    outliner readable and the scene fast.
    """

    def __init__(self) -> None:
        self.verts: list[Vec3] = []
        self.faces: list[tuple[int, ...]] = []
        self.smooth: list[bool] = []
        self.mat_index: list[int] = []

    def add(
        self,
        verts: Sequence[Sequence[float]],
        faces: Sequence[Sequence[int]],
        mat_index: int = 0,
        smooth: bool = False,
    ) -> None:
        for face in faces:
            if not all(0 <= index < len(verts) for index in face):
                raise ValueError(f"face indices {face} exceed {len(verts)} vertices")
        offset = len(self.verts)
        self.verts.extend((float(v[0]), float(v[1]), float(v[2])) for v in verts)
        for face in faces:
            self.faces.append(tuple(offset + i for i in face))
            self.smooth.append(smooth)
            self.mat_index.append(mat_index)

    def build(
        self,
        name: str,
        materials: Sequence[bpy.types.Material],
        coll: bpy.types.Collection,
    ) -> bpy.types.Object:
        for face in self.faces:
            if not all(0 <= index < len(self.verts) for index in face):
                raise ValueError(f"{name}: face indices {face} exceed {len(self.verts)} vertices")
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts, [], self.faces)
        for polygon, is_smooth, index in zip(mesh.polygons, self.smooth, self.mat_index):
            polygon.use_smooth = is_smooth
            polygon.material_index = index
        mesh.validate(verbose=False)
        mesh.update()
        for material in materials:
            mesh.materials.append(material)
        obj = bpy.data.objects.new(name, mesh)
        coll.objects.link(obj)
        return obj


def _new_collection(name: str, parent: bpy.types.Collection) -> bpy.types.Collection:
    coll = bpy.data.collections.new(name)
    parent.children.link(coll)
    return coll


def _rounded_rect_outline(a: float, b: float, c: float, corner_segs: int):
    """A rounded rectangle outline with its outward normals.

    ``a`` and ``b`` are the half extents, ``c`` the corner radius.  The
    outline runs anticlockwise so the faces wound from it point outwards.
    """
    c = max(min(c, a * 0.999, b * 0.999), 1e-5)
    corners = ((a - c, b - c, 0.0), (-(a - c), b - c, 90.0), (-(a - c), -(b - c), 180.0), (a - c, -(b - c), 270.0))
    points = []
    for cx, cy, start in corners:
        for index in range(corner_segs + 1):
            angle = math.radians(start) + (math.pi / 2.0) * index / corner_segs
            points.append((cx + c * math.cos(angle), cy + c * math.sin(angle), math.cos(angle), math.sin(angle)))
    return points


def _rounded_box_geometry(
    hx: float,
    hy: float,
    hz: float,
    radius: float,
    corner_segs: int = 4,
    fillet_segs: int = 3,
):
    """A box whose every edge is rounded with the same radius.

    The cross section at height ``z`` is the inner box grown outwards by
    ``offset``, which follows a quarter circle along the vertical edges
    and shrinks the flat top and bottom faces.  The caps get their own
    vertices so the fillet keeps clean, un-averaged normals.
    """
    r = max(min(radius, hx * 0.98, hy * 0.98, hz * 0.98), 1e-5)
    levels: list[tuple[float, float]] = []
    for index in range(fillet_segs + 1):
        u = r * index / fillet_segs
        levels.append((-hz + u, math.sqrt(max(0.0, 2.0 * r * u - u * u))))
    for index in range(fillet_segs + 1):
        v = r * (1.0 - index / fillet_segs)
        levels.append((hz - v, math.sqrt(max(0.0, 2.0 * r * v - v * v))))

    verts: list[Vec3] = []
    faces: list[tuple[int, ...]] = []
    rings: list[list[int]] = []
    for z, offset in levels:
        outline = _rounded_rect_outline(hx - r + offset, hy - r + offset, offset, corner_segs)
        ring = []
        for x, y, _nx, _ny in outline:
            ring.append(len(verts))
            verts.append((x, y, z))
        rings.append(ring)

    count = len(rings[0])
    for index in range(len(rings) - 1):
        lower = rings[index]
        upper = rings[index + 1]
        for j in range(count):
            k = (j + 1) % count
            faces.append((lower[j], lower[k], upper[k], upper[j]))

    bottom = list(reversed(rings[0]))
    faces.append(tuple(bottom))
    top = list(rings[-1])
    faces.append(tuple(top))
    return verts, faces, len(faces) - 2


def _rounded_box(
    name: str,
    center: Vec3,
    size: Vec3,
    radius: float,
    material: bpy.types.Material | None,
    coll: bpy.types.Collection,
    corner_segs: int = 4,
    fillet_segs: int = 3,
) -> bpy.types.Object:
    verts, faces, first_flat = _rounded_box_geometry(
        size[0] / 2.0, size[1] / 2.0, size[2] / 2.0, radius, corner_segs, fillet_segs
    )
    builder = _MeshBuilder()
    builder.add(verts, faces, 0, True)
    obj = builder.build(name, [material] if material else [], coll)
    for polygon in list(obj.data.polygons)[first_flat:]:
        polygon.use_smooth = False
    obj.location = center
    return obj


def _sphere_geometry(rx: float, ry: float, rz: float, segments: int = 32, rings: int = 18):
    """A UV sphere with outward facing normals."""
    verts: list[Vec3] = [(0.0, 0.0, rz)]
    for row in range(1, rings):
        theta = math.pi * row / rings
        sin_theta = math.sin(theta)
        cos_theta = math.cos(theta)
        for j in range(segments):
            phi = TAU * j / segments
            verts.append((rx * sin_theta * math.cos(phi), ry * sin_theta * math.sin(phi), rz * cos_theta))
    south = len(verts)
    verts.append((0.0, 0.0, -rz))

    faces: list[tuple[int, ...]] = []
    for j in range(segments):
        faces.append((0, 1 + j, 1 + (j + 1) % segments))
    for row in range(rings - 2):
        upper = 1 + row * segments
        lower = upper + segments
        for j in range(segments):
            k = (j + 1) % segments
            faces.append((upper + j, lower + j, lower + k, upper + k))
    last = 1 + (rings - 2) * segments
    for j in range(segments):
        faces.append((south, last + (j + 1) % segments, last + j))
    return verts, faces


def _sphere(
    name: str,
    center: Vec3,
    radii: Vec3,
    material: bpy.types.Material | None,
    coll: bpy.types.Collection,
    segments: int = 32,
    rings: int = 18,
) -> bpy.types.Object:
    verts, faces = _sphere_geometry(radii[0], radii[1], radii[2], segments, rings)
    builder = _MeshBuilder()
    builder.add(verts, faces, 0, True)
    obj = builder.build(name, [material] if material else [], coll)
    obj.location = center
    return obj


def _tube(
    builder: _MeshBuilder,
    points: Sequence[Sequence[float]],
    radii: Sequence[float | tuple[float, float]],
    sides: int = 6,
    mat_index: int = 0,
    closed: bool = False,
    smooth: bool = True,
    caps: bool = True,
) -> None:
    """Sweep a round or oval section along a poly line.

    The frame is parallel transported, so a tube that bends never twists
    and the weave of a basket keeps its strips flat.
    """
    pts = [Vector(p) for p in points]
    count = len(pts)
    if count < 2:
        return
    tangents: list[Vector] = []
    for index in range(count):
        if closed:
            tangent = pts[(index + 1) % count] - pts[(index - 1) % count]
        elif index == 0:
            tangent = pts[1] - pts[0]
        elif index == count - 1:
            tangent = pts[-1] - pts[-2]
        else:
            tangent = pts[index + 1] - pts[index - 1]
        if tangent.length < 1e-9:
            tangent = Vector((0.0, 0.0, 1.0))
        tangents.append(tangent.normalized())

    helper = Vector((0.0, 0.0, 1.0))
    if abs(tangents[0].dot(helper)) > 0.9:
        helper = Vector((1.0, 0.0, 0.0))
    normal = (helper - tangents[0] * helper.dot(tangents[0])).normalized()
    binormal = tangents[0].cross(normal).normalized()

    verts: list[Vec3] = []
    for index in range(count):
        if index > 0:
            rotation = tangents[index - 1].rotation_difference(tangents[index])
            normal = (rotation @ normal).normalized()
            binormal = tangents[index].cross(normal).normalized()
        radius = radii[index]
        if isinstance(radius, tuple):
            radius_a, radius_b = radius
        else:
            radius_a = radius_b = radius
        centre = pts[index]
        for j in range(sides):
            angle = TAU * j / sides
            point = centre + normal * (radius_a * math.cos(angle)) + binormal * (radius_b * math.sin(angle))
            verts.append((point.x, point.y, point.z))

    faces: list[tuple[int, ...]] = []
    rings = count if closed else count - 1
    for index in range(rings):
        current = index
        following = (index + 1) % count
        for j in range(sides):
            k = (j + 1) % sides
            faces.append(
                (
                    current * sides + j,
                    current * sides + k,
                    following * sides + k,
                    following * sides + j,
                )
            )
    if caps and not closed:
        faces.append(tuple(reversed(range(sides))))
        faces.append(tuple((count - 1) * sides + j for j in range(sides)))
    builder.add(verts, faces, mat_index, smooth)


def _lathe(
    builder: _MeshBuilder,
    profile: Sequence[tuple[float, float]],
    segments: int = 40,
    mat_index: int = 0,
    center: Vec3 = (0.0, 0.0, 0.0),
    smooth: bool = True,
) -> None:
    """Revolve a (radius, height) profile around the Z axis.

    A profile that starts and ends at radius zero closes the surface with
    pole vertices, which is how bowls and bells get a solid wall.
    """
    cx, cy, cz = center
    verts: list[Vec3] = []
    rings: list[tuple[str, int]] = []
    for radius, z in profile:
        if radius <= 1e-9:
            rings.append(("pole", len(verts)))
            verts.append((cx, cy, cz + z))
            continue
        rings.append(("ring", len(verts)))
        for j in range(segments):
            angle = TAU * j / segments
            verts.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle), cz + z))

    faces: list[tuple[int, ...]] = []
    for index in range(len(rings) - 1):
        kind_a, start_a = rings[index]
        kind_b, start_b = rings[index + 1]
        if kind_a == "pole" and kind_b == "ring":
            for j in range(segments):
                faces.append((start_a, start_b + (j + 1) % segments, start_b + j))
        elif kind_a == "ring" and kind_b == "pole":
            for j in range(segments):
                faces.append((start_a + j, start_a + (j + 1) % segments, start_b))
        else:
            for j in range(segments):
                k = (j + 1) % segments
                faces.append((start_a + j, start_a + k, start_b + k, start_b + j))
    builder.add(verts, faces, mat_index, smooth)


def _superellipsoid_geometry(
    a: float,
    b: float,
    c: float,
    e_plan: float = 3.2,
    e_vert: float = 2.4,
    segments: int = 44,
    rings: int = 20,
    pinch: float = 0.0,
    dip: float = 0.0,
):
    """A plump pillow: a rounded rectangle plan over a full vertical curve.

    ``e_plan`` shapes the footprint (higher is squarer), ``e_vert`` how
    full the section is, ``pinch`` draws the corners in and ``dip`` settles
    the middle of the top face.
    """
    verts: list[Vec3] = []
    for row in range(rings + 1):
        v = -math.pi / 2.0 + math.pi * row / rings
        cos_v = math.cos(v)
        sin_v = math.sin(v)
        scale_x = max(cos_v, 0.0) ** (2.0 / e_vert)
        height = c * math.copysign(abs(sin_v) ** (2.0 / e_vert), sin_v)
        for j in range(segments):
            u = TAU * j / segments
            cos_u = math.cos(u)
            sin_u = math.sin(u)
            px = math.copysign(abs(cos_u) ** (2.0 / e_plan), cos_u)
            py = math.copysign(abs(sin_u) ** (2.0 / e_plan), sin_u)
            if pinch:
                corner = 2.0 * abs(cos_u * sin_u)
                squeeze = 1.0 - pinch * corner * corner
                px *= squeeze
                py *= squeeze
            x = a * px * scale_x
            y = b * py * scale_x
            z = height
            if dip and height > 0.0:
                falloff = math.exp(-((x / (a * 0.55)) ** 2 + (y / (b * 0.55)) ** 2))
                z -= dip * c * falloff * (height / c)
            verts.append((x, y, z))

    faces: list[tuple[int, ...]] = []
    for row in range(rings):
        lower = row * segments
        upper = lower + segments
        for j in range(segments):
            k = (j + 1) % segments
            faces.append((upper + j, lower + j, lower + k, upper + k))
    return verts, faces


def _leaf_geometry(position: Vector, direction: Vector, length: float, width: float, sides: int = 6):
    """One small leaf blade: an ellipse with a soft fold along the midrib."""
    d = Vector(direction).normalized()
    helper = Vector((0.0, 0.0, 1.0))
    if abs(d.dot(helper)) > 0.9:
        helper = Vector((1.0, 0.0, 0.0))
    side = d.cross(helper).normalized()
    normal = side.cross(d).normalized()

    verts: list[Vec3] = []
    centre = position + d * (length * 0.5)
    verts.append((centre.x, centre.y, centre.z))
    for index in range(sides):
        angle = TAU * index / sides
        along = 0.5 * math.cos(angle)
        across = 0.5 * math.sin(angle)
        point = position + d * (length * (0.5 + along)) + side * (width * across)
        point = point + normal * (0.18 * length * (1.0 - 4.0 * across * across))
        verts.append((point.x, point.y, point.z))
    faces = []
    for index in range(sides):
        faces.append((0, 1 + (index + 1) % sides, 1 + index))
    return verts, faces


# =============================================================================
# materials
# =============================================================================
def _set(node: bpy.types.Node, name: str, value) -> None:
    socket = node.inputs.get(name)
    if socket is not None:
        socket.default_value = value


def _material(name: str):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    output.location = (600, 0)
    bsdf = tree.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (280, 0)
    tree.links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    return mat, tree, bsdf


def _principled(
    name: str,
    color: Vec3,
    roughness: float = 0.5,
    metallic: float = 0.0,
    sheen: float = 0.0,
    coat: float = 0.0,
    ior: float = 1.45,
) -> bpy.types.Material:
    mat, tree, bsdf = _material(name)
    _set(bsdf, "Base Color", (*color, 1.0))
    _set(bsdf, "Roughness", roughness)
    _set(bsdf, "Metallic", metallic)
    _set(bsdf, "IOR", ior)
    _set(bsdf, "Sheen Weight", sheen)
    _set(bsdf, "Sheen Roughness", 0.35)
    _set(bsdf, "Coat Weight", coat)
    _set(bsdf, "Coat Roughness", 0.06)
    return mat


def _principled_node(mat: bpy.types.Material) -> bpy.types.Node:
    for node in mat.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            return node
    raise RuntimeError(f"no principled shader in {mat.name}")


def _noise_bump(
    mat: bpy.types.Material,
    scale: float,
    strength: float,
    distance: float,
    detail: float = 6.0,
) -> None:
    tree = mat.node_tree
    bsdf = _principled_node(mat)
    coord = tree.nodes.new("ShaderNodeTexCoord")
    coord.location = (-760, -240)
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.location = (-540, -240)
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = detail
    bump = tree.nodes.new("ShaderNodeBump")
    bump.location = (-240, -240)
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = distance
    tree.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def _fabric(name: str, color: Vec3, scale: float = 150.0, strength: float = 0.30) -> bpy.types.Material:
    """Woven cotton: two crossed thread directions plus a little fuzz."""
    mat, tree, bsdf = _material(name)
    _set(bsdf, "Base Color", (*color, 1.0))
    _set(bsdf, "Roughness", 0.88)
    _set(bsdf, "Sheen Weight", 0.5)
    _set(bsdf, "Sheen Roughness", 0.30)
    coord = tree.nodes.new("ShaderNodeTexCoord")
    coord.location = (-900, -240)
    waves = []
    for index, direction in enumerate(("X", "Y")):
        wave = tree.nodes.new("ShaderNodeTexWave")
        wave.location = (-680, -180 - index * 180)
        wave.wave_type = "BANDS"
        wave.bands_direction = direction
        wave.wave_profile = "SIN"
        wave.inputs["Scale"].default_value = scale
        wave.inputs["Distortion"].default_value = 1.4
        wave.inputs["Detail"].default_value = 2.0
        tree.links.new(coord.outputs["Object"], wave.inputs["Vector"])
        waves.append(wave)
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.location = (-420, -260)
    mix.blend_type = "ADD"
    mix.inputs["Fac"].default_value = 1.0
    tree.links.new(waves[0].outputs["Fac"], mix.inputs["Color1"])
    tree.links.new(waves[1].outputs["Fac"], mix.inputs["Color2"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.location = (-200, -260)
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.0016
    tree.links.new(mix.outputs["Color"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _wood(name: str, color: Vec3, scale: float = 5.0, roughness: float = 0.42) -> bpy.types.Material:
    """Sawn timber: the grain runs along the object Z axis."""
    mat, tree, bsdf = _material(name)
    _set(bsdf, "Roughness", roughness)
    _set(bsdf, "Specular IOR Level", 0.42)
    coord = tree.nodes.new("ShaderNodeTexCoord")
    coord.location = (-1000, 0)
    mapping = tree.nodes.new("ShaderNodeMapping")
    mapping.location = (-820, 0)
    mapping.inputs["Scale"].default_value = (1.0, 1.0, 0.16)
    wave = tree.nodes.new("ShaderNodeTexWave")
    wave.location = (-620, 0)
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.wave_profile = "SIN"
    wave.inputs["Scale"].default_value = scale
    wave.inputs["Distortion"].default_value = 11.0
    wave.inputs["Detail"].default_value = 4.0
    tree.links.new(coord.outputs["Object"], mapping.inputs["Vector"])
    tree.links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-400, 60)
    ramp.color_ramp.elements[0].color = (color[0] * 0.68, color[1] * 0.66, color[2] * 0.62, 1.0)
    ramp.color_ramp.elements[1].color = (min(color[0] * 1.18, 1.0), min(color[1] * 1.15, 1.0), min(color[2] * 1.12, 1.0), 1.0)
    tree.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.location = (-200, -260)
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.0015
    tree.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _speckled_ceramic(name: str, color: Vec3, scale: float = 120.0, roughness: float = 0.34) -> bpy.types.Material:
    """Coarse pottery: a warm glaze with darker specks fired into it."""
    mat, tree, bsdf = _material(name)
    _set(bsdf, "Roughness", roughness)
    _set(bsdf, "Coat Weight", 0.25)
    _set(bsdf, "Coat Roughness", 0.22)
    coord = tree.nodes.new("ShaderNodeTexCoord")
    coord.location = (-900, 0)
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.location = (-700, 0)
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 8.0
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-500, 0)
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (*color, 1.0)
    ramp.color_ramp.elements[1].position = 0.60
    ramp.color_ramp.elements[1].color = (color[0] * 0.46, color[1] * 0.42, color[2] * 0.38, 1.0)
    tree.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.location = (-260, -260)
    bump.inputs["Strength"].default_value = 0.30
    bump.inputs["Distance"].default_value = 0.0012
    tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _glass(
    name: str,
    color: Vec3 = (0.88, 0.93, 0.98),
    roughness: float = 0.03,
    ior: float = 1.48,
    glassiness: float = 0.86,
) -> bpy.types.Material:
    """Clear glass, mixed with a transparent shader so it never goes black."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    output.location = (400, 0)
    transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
    transparent.location = (0, 120)
    glossy = tree.nodes.new("ShaderNodeBsdfGlass")
    glossy.location = (0, -120)
    glossy.inputs["Color"].default_value = (*color, 1.0)
    glossy.inputs["Roughness"].default_value = roughness
    glossy.inputs["IOR"].default_value = ior
    mix = tree.nodes.new("ShaderNodeMixShader")
    mix.location = (200, 0)
    mix.inputs[0].default_value = glassiness
    tree.links.new(glossy.outputs["BSDF"], mix.inputs[1])
    tree.links.new(transparent.outputs["BSDF"], mix.inputs[2])
    tree.links.new(mix.outputs["Shader"], output.inputs["Surface"])
    return mat


def _leaf_material(name: str, color: Vec3) -> bpy.types.Material:
    """A leaf that glows a little when the window light is behind it."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    output.location = (400, 0)
    bsdf = tree.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (0, 120)
    _set(bsdf, "Base Color", (*color, 1.0))
    _set(bsdf, "Roughness", 0.36)
    _set(bsdf, "Sheen Weight", 0.25)
    translucent = tree.nodes.new("ShaderNodeBsdfTranslucent")
    translucent.location = (0, -140)
    translucent.inputs["Color"].default_value = (*color, 1.0)
    mix = tree.nodes.new("ShaderNodeMixShader")
    mix.location = (200, 0)
    mix.inputs[0].default_value = 0.30
    tree.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
    tree.links.new(translucent.outputs["BSDF"], mix.inputs[2])
    tree.links.new(mix.outputs["Shader"], output.inputs["Surface"])
    return mat


def _sky_material() -> bpy.types.Material:
    """Blue sky over white cloud, lit only by its own emission."""
    mat = bpy.data.materials.new("room_outside_sky")
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    output.location = (620, 0)
    emission = tree.nodes.new("ShaderNodeEmission")
    emission.location = (420, 0)
    emission.inputs["Strength"].default_value = 1.8

    coord = tree.nodes.new("ShaderNodeTexCoord")
    coord.location = (-900, 0)
    separate = tree.nodes.new("ShaderNodeSeparateXYZ")
    separate.location = (-700, 180)
    tree.links.new(coord.outputs["Object"], separate.inputs["Vector"])
    remap = tree.nodes.new("ShaderNodeMapRange")
    remap.location = (-520, 180)
    remap.inputs["From Min"].default_value = 0.0
    remap.inputs["From Max"].default_value = 1.0
    remap.inputs["To Min"].default_value = 0.0
    remap.inputs["To Max"].default_value = 1.0
    tree.links.new(separate.outputs["Z"], remap.inputs["Value"])
    gradient = tree.nodes.new("ShaderNodeValToRGB")
    gradient.location = (-320, 180)
    gradient.color_ramp.elements[0].position = 0.30
    gradient.color_ramp.elements[0].color = (0.12, 0.45, 0.92, 1.0)
    gradient.color_ramp.elements[1].position = 0.92
    gradient.color_ramp.elements[1].color = (0.07, 0.31, 0.78, 1.0)
    tree.links.new(remap.outputs["Result"], gradient.inputs["Fac"])

    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.location = (-700, -220)
    noise.inputs["Scale"].default_value = 26.0
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.55
    tree.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    clouds = tree.nodes.new("ShaderNodeValToRGB")
    clouds.location = (-480, -220)
    clouds.color_ramp.elements[0].position = 0.68
    clouds.color_ramp.elements[1].position = 0.80
    tree.links.new(noise.outputs["Fac"], clouds.inputs["Fac"])

    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.location = (-120, 0)
    mix.blend_type = "MIX"
    tree.links.new(clouds.outputs["Color"], mix.inputs["Fac"])
    tree.links.new(gradient.outputs["Color"], mix.inputs["Color1"])
    mix.inputs["Color2"].default_value = (1.0, 1.0, 0.99, 1.0)
    tree.links.new(mix.outputs["Color"], emission.inputs["Color"])
    tree.links.new(emission.outputs["Emission"], output.inputs["Surface"])
    return mat


def _striped_ball_material(name: str) -> bpy.types.Material:
    """Candy stripes that spiral up the ball."""
    mat, tree, bsdf = _material(name)
    _set(bsdf, "Roughness", 0.13)
    _set(bsdf, "Coat Weight", 0.7)
    _set(bsdf, "Coat Roughness", 0.04)
    coord = tree.nodes.new("ShaderNodeTexCoord")
    coord.location = (-1000, 0)
    separate = tree.nodes.new("ShaderNodeSeparateXYZ")
    separate.location = (-820, 0)
    tree.links.new(coord.outputs["Object"], separate.inputs["Vector"])

    shear = tree.nodes.new("ShaderNodeMath")
    shear.location = (-640, -140)
    shear.operation = "MULTIPLY"
    shear.inputs[1].default_value = 0.55
    tree.links.new(separate.outputs["Z"], shear.inputs[0])
    add = tree.nodes.new("ShaderNodeMath")
    add.location = (-460, -60)
    add.operation = "ADD"
    tree.links.new(separate.outputs["X"], add.inputs[0])
    tree.links.new(shear.outputs["Value"], add.inputs[1])
    angle = tree.nodes.new("ShaderNodeMath")
    angle.location = (-280, -60)
    angle.operation = "ARCTAN2"
    tree.links.new(separate.outputs["Y"], angle.inputs[0])
    tree.links.new(add.outputs["Value"], angle.inputs[1])
    bands = tree.nodes.new("ShaderNodeMath")
    bands.location = (-100, -60)
    bands.operation = "MULTIPLY"
    bands.inputs[1].default_value = 1.5915
    tree.links.new(angle.outputs["Value"], bands.inputs[0])
    fract = tree.nodes.new("ShaderNodeMath")
    fract.location = (80, -60)
    fract.operation = "FRACT"
    tree.links.new(bands.outputs["Value"], fract.inputs[0])

    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.location = (260, 160)
    ramp.color_ramp.interpolation = "CONSTANT"
    palette = [
        (0.94, 0.33, 0.52),
        (0.96, 0.55, 0.20),
        (0.98, 0.80, 0.16),
        (0.62, 0.84, 0.24),
        (0.24, 0.72, 0.52),
        (0.22, 0.56, 0.86),
        (0.40, 0.34, 0.80),
        (0.72, 0.30, 0.72),
        (0.96, 0.36, 0.44),
        (0.96, 0.66, 0.22),
    ]
    elements = ramp.color_ramp.elements
    elements[0].position = 0.0
    elements[0].color = (*palette[0], 1.0)
    elements[1].position = 1.0
    elements[1].color = (*palette[9], 1.0)
    for index in range(1, 9):
        element = elements.new(index / 10.0)
        element.color = (*palette[index], 1.0)
    tree.links.new(fract.outputs["Value"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def _paper_tag_material(name: str) -> bpy.types.Material:
    """A card tag that fades from blue at the top to white at the bottom.

    The tag mesh carries world coordinates, so the gradient is taken from
    the generated bounding box rather than from the object space.
    """
    mat, tree, bsdf = _material(name)
    _set(bsdf, "Roughness", 0.68)
    _set(bsdf, "Sheen Weight", 0.25)
    coord = tree.nodes.new("ShaderNodeTexCoord")
    coord.location = (-700, 0)
    separate = tree.nodes.new("ShaderNodeSeparateXYZ")
    separate.location = (-520, 0)
    tree.links.new(coord.outputs["Generated"], separate.inputs["Vector"])
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-120, 0)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.97, 0.98, 0.99, 1.0)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.40, 0.63, 0.85, 1.0)
    tree.links.new(separate.outputs["Z"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def _build_materials() -> dict[str, bpy.types.Material]:
    """Every material the room needs, built from scratch."""
    mats: dict[str, bpy.types.Material] = {}

    mats["wall"] = _principled("room_wall", (0.845, 0.858, 0.872), 0.66)
    _noise_bump(mats["wall"], 42.0, 0.10, 0.0015)

    mats["ceiling"] = _principled("room_ceiling", (0.885, 0.893, 0.900), 0.72)
    mats["floor"] = _principled("room_floor", (0.905, 0.912, 0.918), 0.11, 0.0, 0.0, 0.35)
    _noise_bump(mats["floor"], 26.0, 0.035, 0.0012)

    mats["trim"] = _principled("room_trim_white", (0.930, 0.925, 0.905), 0.34)
    mats["sill"] = _principled("room_sill_white", (0.918, 0.915, 0.898), 0.30)
    mats["pane"] = _glass("room_window_pane", (0.93, 0.96, 0.99), 0.02, 1.45, 0.98)

    mats["sky"] = _sky_material()
    mats["bark"] = _principled("room_bark", (0.245, 0.185, 0.135), 0.88)
    _noise_bump(mats["bark"], 120.0, 0.45, 0.0025)
    mats["leaf_a"] = _leaf_material("room_leaf_spring_a", (0.235, 0.470, 0.135))
    mats["leaf_b"] = _leaf_material("room_leaf_spring_b", (0.330, 0.575, 0.165))
    mats["leaf_c"] = _leaf_material("room_leaf_spring_c", (0.175, 0.395, 0.115))
    mats["leaf_d"] = _leaf_material("room_leaf_spring_d", (0.430, 0.660, 0.205))

    mats["wicker"] = _principled("room_wicker", (0.615, 0.455, 0.250), 0.78, 0.0, 0.12)
    _noise_bump(mats["wicker"], 180.0, 0.45, 0.0022)
    mats["wicker_inner"] = _principled("room_wicker_inner", (0.360, 0.250, 0.135), 0.85)

    mats["fabric"] = _fabric("room_fabric_cream", (0.905, 0.878, 0.815))
    mats["fabric_white"] = _fabric("room_fabric_white", (0.945, 0.938, 0.922), 190.0, 0.26)
    mats["thread"] = _principled("room_thread", (0.775, 0.740, 0.672), 0.80, 0.0, 0.30)

    mats["wood"] = _wood("room_wood_oak", (0.735, 0.565, 0.360), 5.0, 0.44)
    mats["wood_dark"] = _principled("room_wood_walnut", (0.360, 0.245, 0.150), 0.52)
    _noise_bump(mats["wood_dark"], 90.0, 0.40, 0.0018)

    mats["ceramic"] = _speckled_ceramic("room_ceramic_beige", (0.855, 0.805, 0.700))
    mats["pot"] = _principled("room_pot_white", (0.930, 0.925, 0.905), 0.42)
    mats["plant_leaf"] = _leaf_material("room_plant_leaf", (0.250, 0.520, 0.210))
    mats["plant_stem"] = _principled("room_plant_stem", (0.330, 0.430, 0.185), 0.62)

    mats["gold"] = _principled("room_gold", (0.855, 0.660, 0.255), 0.22, 1.0)
    mats["cord"] = _principled("room_cord", (0.560, 0.530, 0.480), 0.72)
    mats["bead"] = _principled("room_bead_blue", (0.025, 0.24, 0.65), 0.15, 0.1, 0.0, 0.7)
    mats["chime_glass"] = _glass("room_chime_glass", (0.90, 0.94, 0.97), 0.02, 1.49, 0.48)
    mats["tag"] = _paper_tag_material("room_paper_tag")

    mats["pages"] = _principled("room_book_pages", (0.905, 0.880, 0.800), 0.82)
    _noise_bump(mats["pages"], 320.0, 0.55, 0.0009)

    book_colors = [
        ("red", (0.720, 0.215, 0.205)),
        ("blue", (0.215, 0.380, 0.690)),
        ("yellow", (0.885, 0.720, 0.215)),
        ("green", (0.315, 0.565, 0.330)),
        ("lilac", (0.565, 0.400, 0.700)),
        ("orange", (0.880, 0.470, 0.185)),
        ("pink", (0.880, 0.435, 0.565)),
    ]
    for name, color in book_colors:
        mats[f"book_{name}"] = _principled(f"room_book_{name}", color, 0.62)

    pellet_colors = {
        "pink": (0.900, 0.455, 0.520),
        "yellow": (0.930, 0.795, 0.245),
        "blue": (0.375, 0.545, 0.865),
        "green": (0.490, 0.755, 0.360),
        "white": (0.940, 0.935, 0.915),
    }
    for name, color in pellet_colors.items():
        mats[f"pellet_{name}"] = _principled(f"room_pellet_{name}", color, 0.34, 0.0, 0.0, 0.25)

    mats["marble"] = _principled("room_marble_orange", (0.945, 0.430, 0.075), 0.06, 0.0, 0.0, 0.9, 1.5)
    mats["ball"] = _striped_ball_material("room_ball_striped")
    mats["nut"] = _principled("room_nut_shell", (0.330, 0.215, 0.130), 0.46)
    _noise_bump(mats["nut"], 160.0, 0.55, 0.0018)
    return mats


# =============================================================================
# room shell
# =============================================================================
def _build_shell(coll: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    """Floor, walls, ceiling and the four pane window."""
    created: dict[str, bpy.types.Object] = {}
    half = ROOM_HALF_WIDTH
    back = ROOM_BACK_Y
    depth = back - ROOM_FRONT_Y
    mid_y = (back + ROOM_FRONT_Y) / 2.0

    created["floor"] = _rounded_box(
        "room_floor",
        (0.0, mid_y, -FLOOR_THICKNESS / 2.0),
        (2.0 * half + 2.0 * WALL_THICKNESS, depth + WALL_THICKNESS, FLOOR_THICKNESS),
        0.035,
        mats["floor"],
        coll,
        corner_segs=5,
    )
    created["ceiling"] = _rounded_box(
        "room_ceiling",
        (0.0, mid_y, ROOM_HEIGHT + 0.05 - 0.030),
        (2.0 * half + 2.0 * WALL_THICKNESS, depth + WALL_THICKNESS, 0.10),
        0.030,
        mats["ceiling"],
        coll,
        corner_segs=5,
    )
    created["wall_left"] = _rounded_box(
        "room_wall_left",
        (-half - WALL_THICKNESS / 2.0 + 0.030, mid_y, ROOM_HEIGHT / 2.0),
        (WALL_THICKNESS, depth + WALL_THICKNESS, ROOM_HEIGHT),
        0.030,
        mats["wall"],
        coll,
        corner_segs=5,
    )
    created["wall_right"] = _rounded_box(
        "room_wall_right",
        (half + WALL_THICKNESS / 2.0 - 0.030, mid_y, ROOM_HEIGHT / 2.0),
        (WALL_THICKNESS, depth + WALL_THICKNESS, ROOM_HEIGHT),
        0.030,
        mats["wall"],
        coll,
        corner_segs=5,
    )

    # The back wall is four panels around a genuine opening.
    win_bottom = WINDOW_BOTTOM
    win_top = WINDOW_TOP
    wall_centre_y = back + WALL_THICKNESS / 2.0 - 0.018
    below_height = win_bottom + 0.16
    above_height = ROOM_HEIGHT - win_top + 0.06
    side_width = half - WINDOW_HALF

    created["wall_back_below"] = _rounded_box(
        "room_wall_back_below",
        (0.0, wall_centre_y, (win_bottom - 0.10) / 2.0),
        (2.0 * half, WALL_THICKNESS, below_height),
        0.018,
        mats["wall"],
        coll,
    )
    created["wall_back_above"] = _rounded_box(
        "room_wall_back_above",
        (0.0, wall_centre_y, (win_top + ROOM_HEIGHT) / 2.0),
        (2.0 * half, WALL_THICKNESS, above_height),
        0.018,
        mats["wall"],
        coll,
    )
    for side in (-1, 1):
        created[f"wall_back_side_{side}"] = _rounded_box(
            f"room_wall_back_side_{'left' if side < 0 else 'right'}",
            (side * (WINDOW_HALF + side_width / 2.0), wall_centre_y, (win_bottom + win_top) / 2.0),
            (side_width, WALL_THICKNESS, win_top - win_bottom + 0.06),
            0.018,
            mats["wall"],
            coll,
        )

    # --- the window itself -------------------------------------------------
    builder = _MeshBuilder()
    outer_x = WINDOW_HALF + 0.075
    outer_z_low = win_bottom - 0.075
    outer_z_high = win_top + 0.075
    casing_depth = 0.055
    casing_y = back - casing_depth / 2.0
    casing_width = 0.085

    def _casing_bar(cx: float, cz: float, sx: float, sz: float) -> None:
        verts, faces, _flat = _rounded_box_geometry(sx / 2.0, casing_depth / 2.0, sz / 2.0, 0.012, 3, 2)
        offset = len(builder.verts)
        builder.verts.extend((v[0] + cx, v[1] + casing_y, v[2] + cz) for v in verts)
        for face in faces:
            builder.faces.append(tuple(offset + i for i in face))
            builder.smooth.append(True)
            builder.mat_index.append(0)

    _casing_bar(0.0, outer_z_low + casing_width / 2.0, 2.0 * outer_x, casing_width)
    _casing_bar(0.0, outer_z_high - casing_width / 2.0, 2.0 * outer_x, casing_width)
    _casing_bar(-outer_x + casing_width / 2.0, (win_bottom + win_top) / 2.0, casing_width, win_top - win_bottom)
    _casing_bar(outer_x - casing_width / 2.0, (win_bottom + win_top) / 2.0, casing_width, win_top - win_bottom)
    created["window_casing"] = builder.build("room_window_casing", [mats["trim"]], coll)

    # The sash sits back inside the reveal, which makes the pressed rebate.
    sash = _MeshBuilder()
    sash_y = back + 0.030
    sash_width = 0.048
    sash_depth = 0.070

    def _sash_bar(cx: float, cz: float, sx: float, sz: float) -> None:
        verts, faces, _flat = _rounded_box_geometry(sx / 2.0, sash_depth / 2.0, sz / 2.0, 0.008, 3, 2)
        offset = len(sash.verts)
        sash.verts.extend((v[0] + cx, v[1] + sash_y, v[2] + cz) for v in verts)
        for face in faces:
            sash.faces.append(tuple(offset + i for i in face))
            sash.smooth.append(True)
            sash.mat_index.append(0)

    _sash_bar(0.0, win_bottom + sash_width / 2.0, 2.0 * WINDOW_HALF, sash_width)
    _sash_bar(0.0, win_top - sash_width / 2.0, 2.0 * WINDOW_HALF, sash_width)
    _sash_bar(-WINDOW_HALF + sash_width / 2.0, (win_bottom + win_top) / 2.0, sash_width, win_top - win_bottom)
    _sash_bar(WINDOW_HALF - sash_width / 2.0, (win_bottom + win_top) / 2.0, sash_width, win_top - win_bottom)

    mullion_z = (win_bottom + win_top) / 2.0
    _sash_bar(0.0, (win_bottom + win_top) / 2.0, 0.034, win_top - win_bottom)
    _sash_bar(0.0, mullion_z, 2.0 * WINDOW_HALF, 0.034)
    created["window_sash"] = sash.build("room_window_sash", [mats["trim"]], coll)

    # The sill: a board with a recessed groove along its length.
    sill = _MeshBuilder()
    sill_x = outer_x + 0.075
    sill_y = back - 0.055
    sill_depth = 0.230
    sill_z = win_bottom - 0.0175

    def _sill_bar(cx: float, cy: float, cz: float, sx: float, sy: float, sz: float) -> None:
        verts, faces, _flat = _rounded_box_geometry(sx / 2.0, sy / 2.0, sz / 2.0, 0.010, 3, 2)
        offset = len(sill.verts)
        sill.verts.extend((v[0] + cx, v[1] + cy, v[2] + cz) for v in verts)
        for face in faces:
            sill.faces.append(tuple(offset + i for i in face))
            sill.smooth.append(True)
            sill.mat_index.append(0)

    _sill_bar(0.0, sill_y, sill_z, 2.0 * sill_x, sill_depth, 0.035)
    _sill_bar(0.0, sill_y - sill_depth / 2.0 + 0.020, win_bottom + 0.006, 2.0 * sill_x, 0.040, 0.014)
    _sill_bar(0.0, sill_y + sill_depth / 2.0 - 0.038, win_bottom + 0.006, 2.0 * sill_x, 0.048, 0.014)
    created["window_sill"] = sill.build("room_window_sill", [mats["sill"]], coll)

    pane = _rounded_box(
        "room_window_pane",
        (0.0, back + 0.038, (win_bottom + win_top) / 2.0),
        (2.0 * WINDOW_HALF - 0.010, 0.006, win_top - win_bottom - 0.010),
        0.002,
        mats["pane"],
        coll,
        corner_segs=2,
        fillet_segs=1,
    )
    created["window_pane"] = pane
    return created


# =============================================================================
# outside the window
# =============================================================================
def _branch_direction(rng: random.Random, parent: Vector) -> Vector:
    """A child branch direction: inside a cone around the parent."""
    axis = Vector((rng.uniform(-1.0, 1.0), rng.uniform(-1.0, 1.0), rng.uniform(-0.15, 0.15)))
    if axis.length < 1e-6:
        axis = Vector((1.0, 0.0, 0.0))
    axis.normalize()
    rotation = Quaternion(axis, parent.angle(axis) * rng.uniform(0.45, 0.95))
    direction = (rotation @ parent).normalized()
    if direction.z < 0.08:
        direction.z = 0.08
    return direction.normalized()


def _grow_tree(
    branches: _MeshBuilder,
    leaves: _MeshBuilder,
    rng: random.Random,
    start: Vector,
    direction: Vector,
    length: float,
    radius: float,
    depth: int,
    leaf_slots: int,
) -> None:
    """Grow one limb and its children, then hang leaves on the twigs."""
    end = start + direction * length
    bow = Vector((rng.uniform(-1.0, 1.0), rng.uniform(-1.0, 1.0), rng.uniform(-0.25, 0.25))) * length * 0.10
    middle = start + direction * (length * 0.5) + bow
    _tube(branches, [start, middle, end], [radius, radius * 0.68, radius * 0.42], sides=5)

    if depth <= 0:
        count = rng.randint(13, 19)
        for index in range(count):
            t = (index + 0.5) / count
            anchor = start.lerp(end, t)
            leaf_direction = Vector((rng.uniform(-1.0, 1.0), rng.uniform(-1.0, 1.0), rng.uniform(-0.55, 0.75)))
            leaf_direction.normalize()
            verts, faces = _leaf_geometry(
                anchor,
                leaf_direction,
                rng.uniform(0.030, 0.052),
                rng.uniform(0.015, 0.026),
            )
            leaves.add(verts, faces, rng.randrange(leaf_slots), True)
        return

    for _ in range(rng.randint(2, 3)):
        _grow_tree(
            branches,
            leaves,
            rng,
            end,
            _branch_direction(rng, direction),
            length * rng.uniform(0.56, 0.76),
            radius * 0.56,
            depth - 1,
            leaf_slots,
        )


def _build_outside(coll: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    """Blue sky, white cloud and a real spring canopy outside the window."""
    created: dict[str, bpy.types.Object] = {}

    sky_verts = [
        (-1.0, 0.0, -1.0),
        (1.0, 0.0, -1.0),
        (1.0, 0.0, 1.0),
        (-1.0, 0.0, 1.0),
    ]
    sky_builder = _MeshBuilder()
    sky_builder.add(sky_verts, [(0, 1, 2, 3)], 0, False)
    sky = sky_builder.build("room_outside_sky", [mats["sky"]], coll)
    sky.location = (0.0, ROOM_BACK_Y + 3.55, 2.05)
    sky.scale = (9.0, 1.0, 4.6)
    sky.visible_shadow = False
    created["sky"] = sky

    rng = random.Random(90210)
    branches = _MeshBuilder()
    leaves = _MeshBuilder()
    leaf_slots = 4
    for tx, ty, scale in ((-1.30, 2.95, 1.00), (0.10, 3.30, 0.92), (1.42, 2.80, 1.05)):
        trunk_top = Vector((tx, ty, 0.55 * scale))
        _tube(
            branches,
            [(tx, ty, -0.40), (tx + 0.05, ty, 0.12 * scale), tuple(trunk_top)],
            [0.058 * scale, 0.044 * scale, 0.030 * scale],
            sides=6,
        )
        for _ in range(4):
            _grow_tree(
                branches,
                leaves,
                rng,
                trunk_top,
                _branch_direction(rng, Vector((0.0, 0.0, 1.0))),
                0.62 * scale,
                0.026 * scale,
                3,
                leaf_slots,
            )
    # Nearby leafy boughs frame the view through the window.  Each leaf is
    # separate geometry, clustered around branches rather than a flat image.
    for cx, cz in ((-0.75, 0.95), (-0.48, 1.15), (0.62, 1.05)):
        for _ in range(180):
            anchor = Vector((rng.gauss(cx, 0.16), rng.uniform(2.25, 2.75), rng.gauss(cz, 0.14)))
            direction = Vector((rng.uniform(-1, 1), rng.uniform(-0.25, 0.25), rng.uniform(-1, 1))).normalized()
            verts, faces = _leaf_geometry(anchor, direction, rng.uniform(0.06, 0.10), rng.uniform(0.035, 0.055))
            leaves.add(verts, faces, rng.randrange(leaf_slots), True)
    created["branches"] = branches.build("room_outside_branches", [mats["bark"]], coll)
    created["foliage"] = leaves.build(
        "room_outside_foliage",
        [mats["leaf_a"], mats["leaf_b"], mats["leaf_c"], mats["leaf_d"]],
        coll,
    )
    for key in ("branches", "foliage"):
        created[key].location = (0.0, -0.8, 0.85)
    return created


# =============================================================================
# the left side: shelf, books, basket, bedding, pet bed
# =============================================================================
def _add_book(
    builder: _MeshBuilder,
    center: Vec3,
    size: Vec3,
    cover_slot: int,
    page_slot: int,
    lean: float = 0.0,
) -> None:
    """A miniature book: two cover boards, a page block and a spine label.

    ``center`` gives the book in X and Y and the height of its foot in Z;
    ``lean`` tips it about that foot, the way a book leans on its neighbour.
    """
    width, depth, height = size
    board = 0.006
    px, py, pz = center
    cos_lean = math.cos(lean)
    sin_lean = math.sin(lean)

    def _part(dx: float, dy: float, dz: float, sx: float, sy: float, sz: float, slot: int) -> None:
        verts, faces, _flat = _rounded_box_geometry(sx / 2.0, sy / 2.0, sz / 2.0, 0.0035, 2, 1)
        base = len(builder.verts)
        for vx, vy, vz in verts:
            builder.verts.append(
                (
                    px + dx + vx * cos_lean - vz * sin_lean,
                    py + dy + vy,
                    pz + dz + vz * cos_lean + vx * sin_lean,
                )
            )
        for face in faces:
            builder.faces.append(tuple(base + i for i in face))
            builder.smooth.append(True)
            builder.mat_index.append(slot)

    _part(0.0, -depth / 2.0 + board / 2.0, height / 2.0, width, board, height, cover_slot)
    _part(0.0, depth / 2.0 - board / 2.0, height / 2.0, width, board, height, cover_slot)
    _part(0.0, 0.0, height / 2.0, width - 0.004, depth - 2.0 * board + 0.002, height - 0.004, page_slot)
    _part(0.0, -depth / 2.0 - 0.0015, height * 0.70, width * 0.62, 0.002, 0.013, page_slot)


def _build_left(coll: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    """Shelf of books, woven basket with cushions, stacked bedding, pet bed."""
    created: dict[str, bpy.types.Object] = {}
    rng = random.Random(4041)

    # --- the wall shelf ----------------------------------------------------
    shelf_x, shelf_y, shelf_z = SHELF_POS
    shelf = _MeshBuilder()
    board_verts, board_faces, _flat = _rounded_box_geometry(0.310, 0.085, 0.013, 0.010, 4, 2)
    base = len(shelf.verts)
    shelf.verts.extend((v[0] + shelf_x, v[1] + shelf_y, v[2] + shelf_z - 0.013) for v in board_verts)
    for face in board_faces:
        shelf.faces.append(tuple(base + i for i in face))
        shelf.smooth.append(True)
        shelf.mat_index.append(0)
    for side in (-1.0, 1.0):
        bracket_x = shelf_x + side * 0.225
        for piece in (
            (bracket_x, shelf_y + 0.050, shelf_z - 0.070, 0.016, 0.030, 0.090),
            (bracket_x, shelf_y - 0.010, shelf_z - 0.032, 0.016, 0.110, 0.016),
        ):
            verts, faces, _flat = _rounded_box_geometry(piece[3] / 2.0, piece[4] / 2.0, piece[5] / 2.0, 0.006, 2, 1)
            base = len(shelf.verts)
            shelf.verts.extend((v[0] + piece[0], v[1] + piece[1], v[2] + piece[2]) for v in verts)
            for face in faces:
                shelf.faces.append(tuple(base + i for i in face))
                shelf.smooth.append(True)
                shelf.mat_index.append(0)
    created["shelf"] = shelf.build("room_shelf", [mats["trim"]], coll)

    # --- the books ---------------------------------------------------------
    covers = [
        mats["book_red"],
        mats["book_blue"],
        mats["book_yellow"],
        mats["book_green"],
        mats["book_lilac"],
        mats["book_orange"],
        mats["book_pink"],
    ]
    books = _MeshBuilder()
    cover_slots = list(range(7))
    page_slot = 7
    cursor = shelf_x - 0.292
    standing = 0
    while cursor < shelf_x + 0.072 and standing < 13:
        width = rng.uniform(0.026, 0.046)
        height = rng.uniform(0.098, 0.176)
        depth = rng.uniform(0.125, 0.150)
        lean = rng.uniform(-0.05, 0.05) if standing % 5 == 4 else 0.0
        _add_book(
            books,
            (cursor + width / 2.0, shelf_y - 0.004, shelf_z),
            (width, depth, height),
            cover_slots[standing % 7],
            page_slot,
            lean,
        )
        cursor += width + rng.uniform(0.004, 0.009)
        standing += 1
    for index in range(2):
        _add_book(
            books,
            (shelf_x + 0.172, shelf_y - 0.004, shelf_z + 0.026 * index),
            (0.140, 0.130, 0.026),
            cover_slots[(standing + index) % 7],
            page_slot,
        )
    created["books"] = books.build("room_books", covers + [mats["pages"]], coll)

    # --- the wicker basket -------------------------------------------------
    basket = _MeshBuilder()
    bx, by, _bz = BASKET_POS
    basket_height = 0.285
    half_x = 0.185
    half_y = 0.120
    corner = 0.050

    def _basket_outline(t: float, offset: float = 0.0):
        flare_x = half_x + 0.052 * t
        flare_y = half_y + 0.038 * t
        radius = corner + 0.022 * t
        return _rounded_rect_outline(flare_x + offset, flare_y + offset, radius + offset, 8)

    # vertical ribs
    outline = _basket_outline(0.0)
    rib_count = 18
    for index in range(rib_count):
        point_index = int(round(index * len(outline) / rib_count)) % len(outline)
        points = []
        radii = []
        for step in range(9):
            t = step / 8.0
            ring = _basket_outline(t, 0.007)
            x, y, _nx, _ny = ring[point_index]
            points.append((bx + x, by + y, t * basket_height))
            radii.append(0.0090 - 0.0025 * t)
        _tube(basket, points, radii, sides=5)

    # horizontal weavers, alternating in and out for the woven look
    levels = 15
    for level in range(levels):
        t = (level + 0.5) / levels
        ring = _basket_outline(t, 0.006 if level % 2 == 0 else 0.012)
        points = []
        radii = []
        for x, y, _nx, _ny in ring:
            points.append((bx + x, by + y, t * basket_height))
            radii.append((0.0055, 0.0125))
        _tube(basket, points, radii, sides=5, closed=True)

    # rim and base
    rim_ring = _basket_outline(1.0, 0.014)
    rim_points = [(bx + x, by + y, basket_height) for x, y, _nx, _ny in rim_ring]
    _tube(basket, rim_points, [(0.011, 0.018)] * len(rim_points), sides=6, closed=True)
    base_ring = _basket_outline(0.0, 0.006)
    base_points = [(bx + x, by + y, 0.010) for x, y, _nx, _ny in base_ring]
    _tube(basket, base_points, [(0.007, 0.007)] * len(base_points), sides=5, closed=True)

    # the handle arching over the top
    handle_points = []
    handle_radii = []
    for step in range(17):
        t = step / 16.0
        angle = math.pi * t
        handle_points.append(
            (
                bx + math.cos(angle) * 0.205,
                by + 0.0,
                basket_height + 0.035 + math.sin(angle) * 0.115,
            )
        )
        handle_radii.append(0.0085)
    _tube(basket, handle_points, handle_radii, sides=6)
    created["basket"] = basket.build("room_wicker_basket", [mats["wicker"]], coll)

    # an inner liner so the basket is not see through
    liner = _MeshBuilder()
    liner_steps = 5
    for step in range(liner_steps):
        t = step / (liner_steps - 1)
        ring = _basket_outline(t, -0.016)
        z = 0.030 + t * (basket_height - 0.030)
        verts = [(bx + x, by + y, z) for x, y, _nx, _ny in ring]
        if step == 0:
            liner.add(verts, [tuple(range(len(verts)))], 0, False)
            previous_verts = verts
            continue
        faces = []
        for index in range(len(ring)):
            k = (index + 1) % len(ring)
            faces.append((k, index, len(ring) + index, len(ring) + k))
        liner.add(previous_verts + verts, faces, 0, True)
        previous_verts = verts
    created["basket_liner"] = liner.build("room_wicker_liner", [mats["wicker_inner"]], coll)

    # --- cushions in the basket --------------------------------------------
    cushions = _MeshBuilder()
    for index, (dx, dy, dz, tilt) in enumerate(
        ((-0.055, 0.020, 0.280, 0.20), (0.060, -0.030, 0.275, -0.28), (0.005, 0.045, 0.320, 0.12))
    ):
        verts, faces = _superellipsoid_geometry(0.115, 0.092, 0.052, 3.0, 2.4, 30, 14, 0.05, 0.10)
        base = len(cushions.verts)
        cos_t = math.cos(tilt)
        sin_t = math.sin(tilt)
        for vx, vy, vz in verts:
            cushions.verts.append(
                (
                    bx + dx + vx,
                    by + dy + vy * cos_t - vz * sin_t,
                    dz + vy * sin_t + vz * cos_t,
                )
            )
        for face in faces:
            cushions.faces.append(tuple(base + i for i in face))
            cushions.smooth.append(True)
            cushions.mat_index.append(0)
    created["basket_cushions"] = cushions.build("room_basket_cushions", [mats["fabric_white"]], coll)

    # --- three soft pillows stacked in front --------------------------------
    stack = _MeshBuilder()
    sx, sy, _sz = PILLOW_STACK_POS
    for index in range(3):
        width = 0.440 - index * 0.020
        depth = 0.345 - index * 0.014
        height = 0.110
        offset_x = -0.018 + index * 0.014
        offset_y = 0.030 - index * 0.020
        z = 0.055 + index * 0.104
        verts, faces = _superellipsoid_geometry(
            width / 2.0, depth / 2.0, height / 2.0, 3.4, 2.5, 40, 18, 0.10, 0.12
        )
        base = len(stack.verts)
        angle = 0.06 * (index - 1)
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        for vx, vy, vz in verts:
            stack.verts.append(
                (
                    sx + offset_x + vx * cos_a - vy * sin_a,
                    sy + offset_y + vx * sin_a + vy * cos_a,
                    z + vz,
                )
            )
        for face in faces:
            stack.faces.append(tuple(base + i for i in face))
            stack.smooth.append(True)
            stack.mat_index.append(0)

        # the piping seam that runs around the edge of the pillow
        seam_points = []
        for step in range(33):
            u = TAU * step / 32.0
            cos_u = math.cos(u)
            sin_u = math.sin(u)
            px = math.copysign(abs(cos_u) ** (2.0 / 3.4), cos_u)
            py = math.copysign(abs(sin_u) ** (2.0 / 3.4), sin_u)
            corner = 2.0 * abs(cos_u * sin_u)
            squeeze = 1.0 - 0.10 * corner * corner
            seam_points.append(
                (
                    sx + offset_x + (width / 2.0) * px * squeeze * cos_a - (depth / 2.0) * py * squeeze * sin_a,
                    sy + offset_y + (width / 2.0) * px * squeeze * sin_a + (depth / 2.0) * py * squeeze * cos_a,
                    z,
                )
            )
        _tube(stack, seam_points, [0.0055] * len(seam_points), sides=5, closed=True, mat_index=1)
    created["pillow_stack"] = stack.build("room_pillow_stack", [mats["fabric"], mats["thread"]], coll)

    # --- the little bed in the foreground -----------------------------------
    bed = _MeshBuilder()
    cx, cy, _cz = BED_POS
    rx = 0.252
    ry = 0.222

    def _bed_path(inset: float = 0.0):
        points = []
        radii = []
        for step in range(40):
            angle = TAU * step / 40.0
            sin_a = math.sin(angle)
            squeeze = 1.0 - 0.10 * max(0.0, -sin_a)
            thickness = 0.050 + 0.040 * (0.5 + 0.5 * sin_a)
            points.append(
                (
                    cx + (rx - inset) * math.cos(angle),
                    cy + (ry - inset) * squeeze * sin_a,
                    0.008 + thickness,
                )
            )
            radii.append((thickness * 0.80, thickness))
        return points, radii

    rim_points, rim_radii = _bed_path()
    _tube(bed, rim_points, rim_radii, sides=14, closed=True)

    # the padded body the rim sits on, lofted from the floor up
    def _bed_ring(scale: float, z: float) -> list[Vec3]:
        ring = []
        for step in range(40):
            angle = TAU * step / 40.0
            sin_a = math.sin(angle)
            squeeze = 1.0 - 0.10 * max(0.0, -sin_a)
            ring.append((cx + (rx * scale) * math.cos(angle), cy + (ry * scale) * squeeze * sin_a, z))
        return ring

    lower = _bed_ring(0.90, 0.000)
    bed.add(lower, [tuple(reversed(range(40)))], 0, False)
    for scale, z in ((0.985, 0.018), (1.0, 0.046)):
        upper = _bed_ring(scale, z)
        faces = []
        for index in range(40):
            k = (index + 1) % 40
            faces.append((index, k, 40 + k, 40 + index))
        bed.add(lower + upper, faces, 0, True)
        lower = upper

    # a few curved stitch lines over the rim
    for start_angle, span in ((0.35, 1.9), (2.6, 1.7), (4.5, 1.6)):
        stitch_points = []
        for step in range(18):
            t = step / 17.0
            angle = start_angle + span * t
            sin_a = math.sin(angle)
            squeeze = 1.0 - 0.10 * max(0.0, -sin_a)
            thickness = 0.050 + 0.040 * (0.5 + 0.5 * sin_a)
            stitch_points.append(
                (
                    cx + (rx - 0.006) * math.cos(angle),
                    cy + (ry - 0.006) * squeeze * sin_a,
                    0.008 + thickness * 2.0 - 0.002,
                )
            )
        _tube(bed, stitch_points, [0.0035] * len(stitch_points), sides=5, mat_index=1)
    created["pet_bed"] = bed.build("room_pet_bed", [mats["fabric"], mats["thread"]], coll)

    cushion = _MeshBuilder()
    verts, faces = _superellipsoid_geometry(0.190, 0.160, 0.062, 2.6, 2.4, 36, 16, 0.0, 0.16)
    base = len(cushion.verts)
    cushion.verts.extend((v[0] + cx, v[1] + cy, v[2] + 0.062) for v in verts)
    for face in faces:
        cushion.faces.append(tuple(base + i for i in face))
        cushion.smooth.append(True)
        cushion.mat_index.append(0)
    created["bed_cushion"] = cushion.build("room_bed_cushion", [mats["fabric_white"]], coll)

    # Give the bedding enough depth to read behind the character while
    # keeping every piece supported by the floor.
    for key in ("pet_bed", "bed_cushion"):
        obj = created[key]
        obj.scale = (1.15, 1.15, 1.35)
        obj.location = (BED_POS[0] * -0.15 - 0.10, BED_POS[1] * -0.15 - 0.04, 0.0)
    obj = created["pillow_stack"]
    obj.scale = (1.08, 1.08, 1.35)
    obj.location = (PILLOW_STACK_POS[0] * -0.08, PILLOW_STACK_POS[1] * -0.08, 0.0)
    for key in ("basket", "basket_liner", "basket_cushions"):
        obj = created[key]
        obj.scale = (1.08, 1.08, 1.22)
        obj.location = (BASKET_POS[0] * -0.08, BASKET_POS[1] * -0.08, 0.0)
    return created


# =============================================================================
# the right side: wind chime, low table, bowl, plant
# =============================================================================
def _build_chime(
    coll: bpy.types.Collection,
    mats: dict[str, bpy.types.Material],
    name: str,
    anchor: Vec3,
    scale: float,
    tag: bool,
) -> tuple[dict[str, bpy.types.Object], bpy.types.Object]:
    """A glass wind chime that hangs from an empty the caller can swing."""
    created: dict[str, bpy.types.Object] = {}
    ax, ay, az = anchor

    pivot = bpy.data.objects.new(f"{name}_pivot", None)
    pivot.empty_display_type = "PLAIN_AXES"
    pivot.empty_display_size = 0.05
    pivot.location = anchor
    coll.objects.link(pivot)

    bell_bottom = az - 0.42 * scale
    bell_top = bell_bottom + 0.204 * scale
    bead_z = bell_top + 0.062 * scale

    glass = _MeshBuilder()
    profile = [
        (0.010, 0.000),
        (0.020, 0.012),
        (0.040, 0.036),
        (0.060, 0.068),
        (0.074, 0.104),
        (0.082, 0.142),
        (0.085, 0.176),
        (0.086, 0.196),
        (0.083, 0.204),
        (0.077, 0.201),
        (0.074, 0.184),
        (0.070, 0.150),
        (0.062, 0.108),
        (0.049, 0.070),
        (0.031, 0.040),
        (0.012, 0.020),
    ]
    profile = [(radius * 1.16, 0.204 - height) for radius, height in reversed(profile)]
    _lathe(glass, profile, segments=44, center=(ax, ay, bell_bottom), smooth=True)
    bell = glass.build(f"{name}_glass", [mats["chime_glass"]], coll)
    created["glass"] = bell

    rim = _MeshBuilder()
    rim_points = [
        (ax + 0.096 * math.cos(TAU * i / 48), ay + 0.096 * math.sin(TAU * i / 48), bell_bottom + 0.002)
        for i in range(48)
    ]
    _tube(rim, rim_points, [0.0035] * len(rim_points), sides=6, closed=True)
    created["rim"] = rim.build(f"{name}_rim", [mats["chime_glass"]], coll)

    bead = _sphere(
        f"{name}_bead",
        (ax, ay, bead_z),
        (0.026 * scale, 0.026 * scale, 0.030 * scale),
        mats["bead"],
        coll,
        segments=24,
        rings=14,
    )
    created["bead"] = bead

    cord = _MeshBuilder()
    _tube(cord, [(ax, ay, az), (ax, ay, bead_z), (ax, ay, bell_top)], [0.0042, 0.0038, 0.0028], sides=6)
    created["cord"] = cord.build(f"{name}_cord", [mats["cord"]], coll)

    # the clapper on its own thread
    clapper = _MeshBuilder()
    clapper_z = bell_bottom + 0.010 * scale
    _tube(clapper, [(ax, ay, bell_top + 0.004), (ax, ay, clapper_z)], [0.0026, 0.0024], sides=5)
    created["clapper_string"] = clapper.build(f"{name}_clapper_string", [mats["cord"]], coll)

    bell_ball = _sphere(
        f"{name}_clapper",
        (ax, ay, clapper_z - 0.010 * scale),
        (0.022 * scale, 0.022 * scale, 0.024 * scale),
        mats["gold"],
        coll,
        segments=20,
        rings=12,
    )
    created["clapper"] = bell_ball

    if tag:
        tag_z = bell_bottom - 0.255 * scale
        thread = _MeshBuilder()
        _tube(thread, [(ax, ay, bell_bottom), (ax + 0.006, ay, tag_z + 0.046 * scale)], [0.0024, 0.0022], sides=5)
        created["tag_string"] = thread.build(f"{name}_tag_string", [mats["cord"]], coll)

        card = _MeshBuilder()
        verts, faces, _flat = _rounded_box_geometry(0.026 * scale, 0.0035, 0.046 * scale, 0.004, 3, 2)
        base = len(card.verts)
        tilt = 0.10
        for vx, vy, vz in verts:
            card.verts.append(
                (
                    ax + 0.006 + vx,
                    ay + vy - vz * math.sin(tilt),
                    tag_z + vz * math.cos(tilt),
                )
            )
        for face in faces:
            card.faces.append(tuple(base + i for i in face))
            card.smooth.append(True)
            card.mat_index.append(0)
        created["tag"] = card.build(f"{name}_tag", [mats["tag"]], coll)

    # the ceiling mount stays put, everything else swings from the pivot
    mount = _sphere(
        f"{name}_mount",
        (ax, ay, az + 0.006),
        (0.016, 0.016, 0.012),
        mats["trim"],
        coll,
        segments=16,
        rings=10,
    )
    created["mount"] = mount

    inverse = Matrix.Translation(pivot.location).inverted()
    for key, obj in created.items():
        if obj is mount:
            continue
        obj.parent = pivot
        obj.matrix_parent_inverse = inverse
    return created, pivot


def _build_right(coll: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    """Wind chime, the low wooden table, the food bowl and the plant."""
    created: dict[str, bpy.types.Object] = {}

    chime_parts, pivot = _build_chime(coll, mats, "room_chime", CHIME_POS, 1.0, True)
    created.update(chime_parts)
    created["chime"] = pivot

    # --- the low table ------------------------------------------------------
    tx, ty, _tz = TABLE_POS
    table_top = 0.262
    table = _MeshBuilder()

    def _table_piece(cx: float, cy: float, cz: float, sx: float, sy: float, sz: float, slot: int = 0) -> None:
        verts, faces, _flat = _rounded_box_geometry(sx / 2.0, sy / 2.0, sz / 2.0, 0.008, 3, 2)
        base = len(table.verts)
        table.verts.extend((v[0] + cx, v[1] + cy, v[2] + cz) for v in verts)
        for face in faces:
            table.faces.append(tuple(base + i for i in face))
            table.smooth.append(True)
            table.mat_index.append(slot)

    # three planks with a thin backing board so the gaps read as joints
    _table_piece(tx, ty, table_top - 0.014, 0.560, 0.380, 0.028)
    plank = 0.126
    for index in range(3):
        _table_piece(tx, ty - plank / 2.0 + index * plank, table_top + 0.007, 0.552, plank - 0.004, 0.014)
    for dx in (-0.232, 0.232):
        for dy in (-0.148, 0.148):
            _table_piece(tx + dx, ty + dy, table_top / 2.0, 0.034, 0.034, table_top)
    _table_piece(tx, ty, 0.072, 0.470, 0.300, 0.016)
    created["table"] = table.build("room_low_table", [mats["wood"]], coll)

    # --- the shallow ceramic food bowl --------------------------------------
    bx, by, bz = BOWL_POS
    bowl = _MeshBuilder()
    profile = [
        (0.000, 0.000),
        (0.040, 0.000),
        (0.062, 0.004),
        (0.082, 0.016),
        (0.098, 0.034),
        (0.110, 0.056),
        (0.117, 0.076),
        (0.120, 0.086),
        (0.118, 0.092),
        (0.110, 0.090),
        (0.104, 0.074),
        (0.092, 0.050),
        (0.074, 0.028),
        (0.048, 0.014),
        (0.000, 0.010),
    ]
    _lathe(bowl, profile, segments=48, center=(bx, by, bz), smooth=True)
    created["bowl"] = bowl.build("room_food_bowl", [mats["ceramic"]], coll)

    # the pellets heaped in the bowl
    pellet_names = ["pink", "yellow", "blue", "green", "white"]
    pellets = _MeshBuilder()
    rng = random.Random(777)
    for index in range(54):
        angle = rng.uniform(0.0, TAU)
        radius = math.sqrt(rng.random()) * 0.092
        mound = 0.040 * (1.0 - (radius / 0.100) ** 2)
        height = rng.uniform(0.026, 0.060) + mound
        size = rng.uniform(0.0105, 0.0165)
        verts, faces = _sphere_geometry(size, size, size * 0.92, 10, 6)
        base = len(pellets.verts)
        pellets.verts.extend((v[0] + bx + math.cos(angle) * radius, v[1] + by + math.sin(angle) * radius, v[2] + bz + height) for v in verts)
        for face in faces:
            pellets.faces.append(tuple(base + i for i in face))
            pellets.smooth.append(True)
            pellets.mat_index.append(index % 5)
    created["pellets"] = pellets.build(
        "room_bowl_pellets",
        [mats[f"pellet_{name}"] for name in pellet_names],
        coll,
    )

    # --- the little plant in a white square pot ------------------------------
    px, py, _pz = PLANT_POS
    pot = _MeshBuilder()
    pot_profile = [
        (0.000, 0.000),
        (0.056, 0.000),
        (0.060, 0.006),
        (0.062, 0.090),
        (0.066, 0.122),
        (0.066, 0.132),
        (0.058, 0.134),
        (0.056, 0.120),
        (0.053, 0.090),
        (0.000, 0.084),
    ]
    _lathe(pot, pot_profile, segments=40, center=(px, py, 0.0), smooth=True)
    created["plant_pot"] = pot.build("room_plant_pot", [mats["pot"]], coll)

    stems = _MeshBuilder()
    leaves = _MeshBuilder()
    rng = random.Random(31415)
    for stem_index in range(6):
        angle = TAU * stem_index / 6.0 + rng.uniform(-0.25, 0.25)
        lean = rng.uniform(0.10, 0.26)
        height = rng.uniform(0.17, 0.30)
        base = Vector((px + rng.uniform(-0.014, 0.014), py + rng.uniform(-0.014, 0.014), 0.086))
        points = []
        radii = []
        for step in range(7):
            t = step / 6.0
            bow = math.sin(t * math.pi * 0.5) * lean
            points.append(
                (
                    base.x + math.cos(angle) * bow,
                    base.y + math.sin(angle) * bow,
                    base.z + height * t,
                )
            )
            radii.append(0.0038 - 0.0016 * t)
        _tube(stems, points, radii, sides=5)

        leaf_count = rng.randint(4, 6)
        for leaf_index in range(leaf_count):
            t = 0.32 + 0.68 * (leaf_index + rng.uniform(0.0, 0.4)) / leaf_count
            t = min(t, 1.0)
            index = min(int(t * 6), 6)
            anchor = Vector(points[index])
            leaf_angle = angle + rng.uniform(-1.1, 1.1)
            direction = Vector((math.cos(leaf_angle), math.sin(leaf_angle), rng.uniform(0.10, 0.55)))
            direction.normalize()
            verts, faces = _leaf_geometry(
                anchor,
                direction,
                rng.uniform(0.040, 0.060),
                rng.uniform(0.026, 0.038),
            )
            leaves.add(verts, faces, 0, True)
    created["plant_stems"] = stems.build("room_plant_stems", [mats["plant_stem"]], coll)
    created["plant_leaves"] = leaves.build("room_plant_leaves", [mats["plant_leaf"]], coll)
    return created


# =============================================================================
# toys on the floor
# =============================================================================
def _build_toys(coll: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    """The orange marble, the striped balls and the little nut."""
    created: dict[str, bpy.types.Object] = {}

    mx, my, mz = MARBLE_POS
    created["orange_marble"] = _sphere(
        "room_orange_marble", (mx, my, mz), (0.055, 0.055, 0.055), mats["marble"], coll, segments=32, rings=18
    )

    for name, position, radius in (
        ("room_toy_ball_a", BALL_A_POS, BALL_A_POS[2]),
        ("room_toy_ball_b", BALL_B_POS, BALL_B_POS[2]),
    ):
        created[name] = _sphere(name, position, (radius, radius, radius), mats["ball"], coll, segments=44, rings=24)

    nx, ny, nz = NUT_POS
    nut = _MeshBuilder()
    verts, faces = _sphere_geometry(0.034, 0.030, 0.029, 28, 16)
    base = len(nut.verts)
    for vx, vy, vz in verts:
        angle = math.atan2(vy, vx)
        lobe = 1.0 + 0.055 * math.cos(4.0 * angle)
        nut.verts.append((nx + vx * lobe, ny + vy * lobe, nz + vz))
    for face in faces:
        nut.faces.append(tuple(base + i for i in face))
        nut.smooth.append(True)
        nut.mat_index.append(0)
    created["nut"] = nut.build("room_nut", [mats["nut"]], coll)

    # a groove running over the top of the shell
    seam = _MeshBuilder()
    seam_points = []
    for step in range(21):
        t = -1.25 + 2.5 * step / 20.0
        seam_points.append((nx, ny + 0.0305 * math.sin(t), nz + 0.0288 * math.cos(t)))
    _tube(seam, seam_points, [0.0026] * len(seam_points), sides=5, mat_index=1)
    created["nut_seam"] = seam.build("room_nut_seam", [mats["nut"], mats["wood_dark"]], coll)
    return created


# =============================================================================
# entry point
# =============================================================================
def build_room() -> dict[str, bpy.types.Object]:
    """Build the whole static room and return the objects it created.

    The returned mapping always carries ``"chime"``: an empty at the point
    where the wind chime hangs from the ceiling.  Rotating that empty swings
    the whole chime, because every part of it is parented to it with a
    parent inverse that leaves the parts where they were built.
    """
    root = bpy.data.collections.new("room_diorama")
    bpy.context.scene.collection.children.link(root)

    shell_coll = _new_collection("room_shell", root)
    outside_coll = _new_collection("room_outside", root)
    left_coll = _new_collection("room_left", root)
    right_coll = _new_collection("room_right", root)
    toys_coll = _new_collection("room_toys", root)

    mats = _build_materials()

    created: dict[str, bpy.types.Object] = {}
    created.update(_build_shell(shell_coll, mats))
    created.update(_build_outside(outside_coll, mats))
    created.update(_build_left(left_coll, mats))
    created.update(_build_right(right_coll, mats))
    created.update(_build_toys(toys_coll, mats))
    return created
