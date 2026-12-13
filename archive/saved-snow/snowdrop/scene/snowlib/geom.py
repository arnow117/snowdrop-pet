"""Procedural geometry helpers for the snow diorama.

Every object in the scene is generated from explicit vertex data so the
resulting .blend is fully self-contained: no image textures, no linked
libraries, no simulation caches.
"""

from __future__ import annotations

import math
from typing import Iterable, Sequence

import bpy
import numpy as np
from mathutils import Matrix, Vector

TAU = math.tau
Vec3 = tuple[float, float, float]


def reset_scene() -> None:
    """Start from an empty file so repeated builds are deterministic."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def link(obj: bpy.types.Object) -> bpy.types.Object:
    """Link an object into the scene collection."""
    bpy.context.scene.collection.objects.link(obj)
    return obj


def mesh_object(
    name: str,
    verts: Sequence[Sequence[float]],
    faces: Sequence[Sequence[int]],
    material: bpy.types.Material | None = None,
    smooth: bool = True,
) -> bpy.types.Object:
    """Build a mesh object from raw vertex and face lists."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    mesh.validate(verbose=False)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    link(obj)
    if material is not None:
        mesh.materials.append(material)
    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
    return obj


class MeshBuilder:
    """Accumulates many small parts into a single mesh object.

    The Christmas tree alone would otherwise need several hundred separate
    objects; batching them keeps the outliner readable and the scene fast.
    """

    def __init__(self) -> None:
        self.verts: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, ...]] = []
        self.mat_ids: list[int] = []

    def add(
        self,
        verts: Sequence[Sequence[float]],
        faces: Sequence[Sequence[int]],
        mat_index: int = 0,
    ) -> None:
        offset = len(self.verts)
        self.verts.extend(tuple(v) for v in verts)
        for face in faces:
            self.faces.append(tuple(offset + i for i in face))
            self.mat_ids.append(mat_index)

    def build(
        self,
        name: str,
        materials: Sequence[bpy.types.Material],
        smooth: bool = False,
    ) -> bpy.types.Object:
        obj = mesh_object(name, self.verts, self.faces, None, smooth)
        for material in materials:
            obj.data.materials.append(material)
        for poly, mat_index in zip(obj.data.polygons, self.mat_ids):
            poly.material_index = min(mat_index, max(len(materials) - 1, 0))
        return obj


def ellipsoid(
    name: str,
    center: Vec3,
    axes: Vec3,
    material: bpy.types.Material | None = None,
    segments: int = 48,
    rings: int = 24,
    rotation: Vec3 | None = None,
    smooth: bool = True,
) -> bpy.types.Object:
    """A scaled UV sphere with the scale baked into the vertices.

    Baking the scale keeps every object at unit scale, which makes the
    ellipsoid maths in :mod:`snowlib.fur` and the analytic surface helpers
    in :func:`ellipsoid_surface` valid in world space.
    """
    theta = np.linspace(0.0, math.pi, rings + 1)
    phi = np.linspace(0.0, TAU, segments, endpoint=False)
    sin_theta = np.sin(theta)
    cos_theta = np.cos(theta)

    north = np.array([[0.0, 0.0, axes[2]]])
    south = np.array([[0.0, 0.0, -axes[2]]])
    middle = np.stack(
        [
            (sin_theta[1:-1, None] * np.cos(phi)[None, :] * axes[0]),
            (sin_theta[1:-1, None] * np.sin(phi)[None, :] * axes[1]),
            np.repeat(cos_theta[1:-1, None], segments, axis=1) * axes[2],
        ],
        axis=-1,
    ).reshape(-1, 3)
    verts = np.concatenate([north, middle, south], axis=0)

    rows = rings - 1
    faces: list[tuple[int, ...]] = []
    row_start = 1
    for j in range(segments):
        j_next = (j + 1) % segments
        faces.append((0, row_start + j, row_start + j_next))
    for i in range(rows - 1):
        base = row_start + i * segments
        nxt = base + segments
        for j in range(segments):
            j_next = (j + 1) % segments
            faces.append((base + j, nxt + j, nxt + j_next, base + j_next))
    last = row_start + (rows - 1) * segments
    for j in range(segments):
        j_next = (j + 1) % segments
        faces.append((len(verts) - 1, last + j_next, last + j))

    obj = mesh_object(name, verts, faces, material, smooth)
    obj.location = center
    if rotation is not None:
        obj.rotation_euler = rotation
    return obj


def ellipsoid_surface(
    center: Vec3, axes: Vec3, direction: Sequence[float]
) -> tuple[Vector, Vector]:
    """Exact point and outward normal on an axis-aligned ellipsoid.

    Used to seat eyes, nose, paws and the mouth line *on* the surface
    instead of guessing coordinates, which is what made the earlier
    character look detached.
    """
    unit = Vector(direction).normalized()
    point = Vector(
        (
            center[0] + unit.x * axes[0],
            center[1] + unit.y * axes[1],
            center[2] + unit.z * axes[2],
        )
    )
    normal = Vector(
        (unit.x / axes[0], unit.y / axes[1], unit.z / axes[2])
    ).normalized()
    return point, normal


def box(
    name: str,
    center: Vec3,
    size: Vec3,
    material: bpy.types.Material | None = None,
    bevel: float = 0.0,
    segments: int = 3,
) -> bpy.types.Object:
    """An axis-aligned cube, optionally with rounded edges."""
    hx, hy, hz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    verts = [
        (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
        (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz),
    ]
    faces = [
        (0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
        (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
    ]
    obj = mesh_object(name, verts, faces, material, False)
    obj.location = center
    if bevel > 0.0:
        modifier = obj.modifiers.new("soft edges", "BEVEL")
        modifier.width = bevel
        modifier.segments = segments
        modifier.limit_method = "ANGLE"
        weighted = obj.modifiers.new("weighted normals", "WEIGHTED_NORMAL")
        weighted.keep_sharp = True
    return obj


def cylinder(
    name: str,
    center: Vec3,
    radius: float,
    depth: float,
    material: bpy.types.Material | None = None,
    vertices: int = 32,
    radius_top: float | None = None,
    rotation: Vec3 | None = None,
    smooth: bool = True,
) -> bpy.types.Object:
    """A cylinder or truncated cone."""
    top = radius if radius_top is None else radius_top
    builder = MeshBuilder()
    ring_a, ring_b = [], []
    for j in range(vertices):
        angle = TAU * j / vertices
        ring_a.append((radius * math.cos(angle), radius * math.sin(angle), -depth / 2.0))
        ring_b.append((top * math.cos(angle), top * math.sin(angle), depth / 2.0))
    verts = ring_a + ring_b
    faces: list[tuple[int, ...]] = []
    for j in range(vertices):
        j_next = (j + 1) % vertices
        faces.append((j, j_next, vertices + j_next, vertices + j))
    faces.append(tuple(range(vertices - 1, -1, -1)))
    faces.append(tuple(range(vertices, 2 * vertices)))
    builder.add(verts, faces)
    obj = builder.build(name, [material] if material else [], smooth)
    obj.location = center
    if rotation is not None:
        obj.rotation_euler = rotation
    return obj


def lathe(
    builder: MeshBuilder,
    profile: Sequence[tuple[float, float]],
    segments: int = 40,
    mat_index: int = 0,
    center: Vec3 = (0.0, 0.0, 0.0),
) -> None:
    """Revolve a 2D (radius, height) profile around the Z axis."""
    rows = []
    for radius, height in profile:
        rows.append(
            [
                (
                    center[0] + radius * math.cos(TAU * j / segments),
                    center[1] + radius * math.sin(TAU * j / segments),
                    center[2] + height,
                )
                for j in range(segments)
            ]
        )
    for i in range(len(rows) - 1):
        for j in range(segments):
            j_next = (j + 1) % segments
            builder.add(
                rows[i] + rows[i + 1],
                [(j, j_next, segments + j_next, segments + j)],
                mat_index,
            )


def torus(
    name: str,
    center: Vec3,
    major_radius: float,
    minor_radius: float,
    material: bpy.types.Material | None = None,
    rotation: Vec3 | None = None,
    major_segments: int = 40,
    minor_segments: int = 16,
) -> bpy.types.Object:
    """A torus, used for the mug handle and the hamster's eyelids."""
    builder = MeshBuilder()
    verts, faces = [], []
    for i in range(major_segments):
        u = TAU * i / major_segments
        for j in range(minor_segments):
            v = TAU * j / minor_segments
            radius = major_radius + minor_radius * math.cos(v)
            verts.append((radius * math.cos(u), radius * math.sin(u), minor_radius * math.sin(v)))
    for i in range(major_segments):
        i_next = (i + 1) % major_segments
        for j in range(minor_segments):
            j_next = (j + 1) % minor_segments
            a = i * minor_segments + j
            b = i * minor_segments + j_next
            c = i_next * minor_segments + j_next
            d = i_next * minor_segments + j
            faces.append((a, b, c, d))
    builder.add(verts, faces)
    obj = builder.build(name, [material] if material else [], True)
    obj.location = center
    if rotation is not None:
        obj.rotation_euler = rotation
    return obj


def spindle(
    builder: MeshBuilder,
    base: Vec3,
    tip: Vec3,
    radius: float,
    sides: int = 4,
    mat_index: int = 0,
) -> None:
    """A tapered needle-like prism from ``base`` to ``tip``."""
    axis = Vector(tip) - Vector(base)
    length = axis.length
    if length < 1e-6:
        return
    axis = axis / length
    helper = Vector((0.0, 0.0, 1.0))
    if abs(axis.dot(helper)) > 0.95:
        helper = Vector((1.0, 0.0, 0.0))
    u = axis.cross(helper).normalized()
    v = axis.cross(u).normalized()
    ring = []
    for j in range(sides):
        angle = TAU * j / sides
        point = Vector(base) + u * (radius * math.cos(angle)) + v * (radius * math.sin(angle))
        ring.append(tuple(point))
    verts = ring + [tuple(tip)]
    faces = [(j, (j + 1) % sides, sides) for j in range(sides)]
    builder.add(verts, faces, mat_index)


def star(
    builder: MeshBuilder,
    center: Vec3,
    outer_radius: float,
    inner_radius: float,
    points: int = 5,
    depth: float = 0.02,
    mat_index: int = 0,
    facing: str = "front",
) -> None:
    """A five pointed star, extruded, standing upright in the XY sense."""
    outline: list[tuple[float, float]] = []
    for i in range(points * 2):
        angle = math.pi / 2.0 + TAU * i / (points * 2)
        radius = outer_radius if i % 2 == 0 else inner_radius
        outline.append((radius * math.cos(angle), radius * math.sin(angle)))
    half = depth / 2.0
    front = [(center[0] + x, center[1] - half, center[2] + y) for x, y in outline]
    back = [(center[0] + x, center[1] + half, center[2] + y) for x, y in outline]
    count = len(outline)
    faces = [tuple(range(count)), tuple(range(count, 2 * count))]
    for i in range(count):
        i_next = (i + 1) % count
        faces.append((i, count + i, count + i_next, i_next))
    builder.add(front + back, faces, mat_index)


def poly_tube(
    name: str,
    points: Sequence[Vec3],
    radius: float,
    material: bpy.types.Material | None = None,
    bevel_resolution: int = 3,
    smooth: bool = True,
) -> bpy.types.Object:
    """A round tube swept along a poly-line; used for wires and whiskers."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 2
    curve.bevel_depth = radius
    curve.bevel_resolution = bevel_resolution
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for point, coord in zip(spline.points, points):
        point.co = (coord[0], coord[1], coord[2], 1.0)
    obj = bpy.data.objects.new(name, curve)
    link(obj)
    if material is not None:
        curve.materials.append(material)
    if smooth:
        for spline in curve.splines:
            spline.use_smooth = True
    return obj


def grid_snow(
    name: str,
    center: Vec3,
    size: Vec3,
    material: bpy.types.Material | None = None,
    subdivisions: int = 24,
    amplitude: float = 0.012,
    phase: float = 0.0,
) -> bpy.types.Object:
    """A gently uneven snow patch modelled as displaced geometry."""
    nx, ny = subdivisions, max(3, subdivisions // 3)
    verts, faces = [], []
    for i in range(nx + 1):
        for j in range(ny + 1):
            u = i / nx
            v = j / ny
            x = center[0] + (u - 0.5) * size[0]
            y = center[1] + (v - 0.5) * size[1]
            z = center[2] + amplitude * (
                math.sin(u * 9.1 + phase) * math.cos(v * 6.7 - phase)
                + 0.45 * math.sin(u * 21.0 - phase * 1.7)
            )
            verts.append((x, y, z))
    for i in range(nx):
        for j in range(ny):
            a = i * (ny + 1) + j
            b = a + ny + 1
            faces.append((a, b, b + 1, a + 1))
    return mesh_object(name, verts, faces, material, True)


def look_at(obj: bpy.types.Object, target: Sequence[float]) -> None:
    """Aim an object's -Z axis at ``target``."""
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def local_matrix(obj: bpy.types.Object) -> Matrix:
    """The object's own transform, computed directly from its channels.

    ``Object.matrix_world`` is only refreshed by a depsgraph evaluation, so
    it is stale if it is read straight after setting a location. Building
    the matrix by hand avoids a full scene update for every object.
    """
    return Matrix.LocRotScale(obj.location, obj.rotation_euler, obj.scale)


def world_matrix(obj: bpy.types.Object) -> Matrix:
    """World transform, following Blender's parenting formula."""
    matrix = local_matrix(obj)
    if obj.parent is not None:
        matrix = world_matrix(obj.parent) @ obj.matrix_parent_inverse @ matrix
    return matrix


def parent_keep_world(child: bpy.types.Object, parent: bpy.types.Object) -> None:
    """Parent without moving the child, so poses animate as one unit."""
    child.parent = parent
    child.matrix_parent_inverse = local_matrix(parent).inverted()


def apply_boolean(
    target: bpy.types.Object,
    cutter: bpy.types.Object,
    operation: str = "DIFFERENCE",
) -> None:
    """Apply a boolean modifier and remove the cutter."""
    modifier = target.modifiers.new("boolean", "BOOLEAN")
    modifier.operation = operation
    modifier.object = cutter
    modifier.solver = "EXACT"
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    for poly in target.data.polygons:
        poly.use_smooth = True


def set_constant_interpolation(id_block: bpy.types.ID, data_path: str) -> None:
    """Force CONSTANT interpolation on every fcurve touching ``data_path``."""
    animation = getattr(id_block, "animation_data", None)
    if animation is None or animation.action is None:
        return
    for fcurve in animation.action.fcurves:
        if fcurve.data_path == data_path:
            for key in fcurve.keyframe_points:
                key.interpolation = "CONSTANT"


def angular_keyframes(obj: bpy.types.Object, data_path: str, frames: Iterable[int]) -> None:
    """Set CONSTANT interpolation for a boolean-style animation channel."""
    for frame in frames:
        obj.keyframe_insert(data_path, frame=frame)
    set_constant_interpolation(obj, data_path)


def sculpted_lathe(
    name: str,
    rings: Sequence[tuple[float, float, float, float]],
    segments: int = 64,
    bumps: Sequence[tuple[Sequence[float], Sequence[float], float]] = (),
    material: bpy.types.Material | None = None,
    subdiv: int = 2,
    cap_bottom: bool = True,
) -> bpy.types.Object:
    """One continuous body and head built from horizontal cross sections.

    ``rings`` holds ``(z, half_width_x, half_depth_y, centre_y)``. The
    profile carries the pear shaped lower body into the wide mochi head
    without a neck, so the silhouette never reads as a stack of spheres.

    ``bumps`` displaces the surface along its own normal and is how the
    cheek pouches, the shallow eye sockets, the muzzle and the smile are
    shaped directly into the same continuous surface.
    """
    rows = len(rings)
    verts: list[tuple[float, float, float]] = []
    for z, half_x, half_y, centre_y in rings:
        for index in range(segments):
            angle = TAU * index / segments
            verts.append(
                (
                    half_x * math.cos(angle),
                    centre_y + half_y * math.sin(angle),
                    z,
                )
            )
    faces: list[tuple[int, ...]] = []
    for row in range(rows - 1):
        base = row * segments
        nxt = base + segments
        for index in range(segments):
            nxt_index = (index + 1) % segments
            # The ring runs anticlockwise and the profile runs upwards, so
            # the outward normal needs the ring edge first. Winding this
            # the other way turns every normal inwards, which hides the
            # fur inside the body and pushes the mouth cavity out.
            faces.append((base + index, base + nxt_index, nxt + nxt_index, nxt + index))
    if cap_bottom:
        centre_index = len(verts)
        verts.append((0.0, rings[0][3], rings[0][0]))
        for index in range(segments):
            faces.append((centre_index, (index + 1) % segments, index))
    top_index = len(verts)
    verts.append((0.0, rings[-1][3], rings[-1][0]))
    last = (rows - 1) * segments
    for index in range(segments):
        faces.append((top_index, last + index, last + (index + 1) % segments))

    obj = mesh_object(name, verts, faces, material, True)

    if bumps:
        _apply_bumps(obj, bumps)
    if subdiv:
        modifier = obj.modifiers.new("soften", "SUBSURF")
        modifier.levels = subdiv
        modifier.render_levels = subdiv
    return obj


def _apply_bumps(
    obj: bpy.types.Object,
    bumps: Sequence[tuple[Sequence[float], Sequence[float], float]],
) -> None:
    """Push the surface along its normal with a set of ellipsoidal bumps."""
    import numpy as np

    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        count = len(mesh.vertices)
        coords = np.empty(count * 3, dtype=np.float64)
        mesh.vertices.foreach_get("co", coords)
        coords = coords.reshape(-1, 3)
        normals = np.empty(count * 3, dtype=np.float64)
        mesh.vertex_normals.foreach_get("vector", normals)
        normals = normals.reshape(-1, 3)
        normals /= np.linalg.norm(normals, axis=1, keepdims=True) + 1e-12
    finally:
        evaluated.to_mesh_clear()

    for centre, radius, amplitude in bumps:
        centre_array = np.asarray(centre, dtype=np.float64)
        radius_array = np.asarray(radius, dtype=np.float64)
        delta = coords - centre_array
        distance = np.sum((delta / radius_array) ** 2, axis=1)
        influence = np.where(distance < 1.0, (1.0 - distance) ** 2, 0.0)
        coords += normals * (influence * amplitude)[:, None]

    mesh = obj.data
    mesh.vertices.foreach_set("co", coords.ravel())
    mesh.update()


def refresh_depsgraph() -> None:
    """Force a depsgraph evaluation before a batch of surface casts."""
    bpy.context.view_layer.update()


def ray_surface(
    obj: bpy.types.Object,
    origin: Sequence[float],
    direction: Sequence[float],
    update: bool = True,
) -> tuple[Vector | None, Vector | None]:
    """Cast at one object and return the hit point and normal.

    Features are placed by casting at the finished surface rather than by
    guessing coordinates, so they sit on the mesh wherever sculpting moved
    it. The cast is made against this object alone: a scene wide cast
    would land on the room behind the character instead.
    """
    if update:
        bpy.context.view_layer.update()
    inverse = obj.matrix_world.inverted()
    local_origin = inverse @ Vector(origin)
    local_direction = (inverse.to_3x3() @ Vector(direction)).normalized()
    hit, location, normal, _index = obj.ray_cast(local_origin, local_direction)
    if not hit:
        print(
            f"RAY MISS {obj.name} origin={tuple(round(v, 3) for v in origin)} "
            f"direction={tuple(round(v, 3) for v in direction)} "
            f"local_origin={tuple(round(v, 3) for v in local_origin)} "
            f"verts={len(obj.data.vertices)}",
            flush=True,
        )
        return None, None
    world_location = obj.matrix_world @ location
    world_normal = (obj.matrix_world.inverted().to_3x3().transposed() @ normal).normalized()
    return world_location, world_normal
