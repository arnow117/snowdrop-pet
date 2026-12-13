"""Procedural geometry helpers for the embrace scene.

Everything is generated from explicit vertex data so the .blend stays self
contained: no linked libraries, no simulation caches.  The helpers are
adapted from the snowdrop scene, which is known to run on this Blender
build, and add the pieces the squirrel needs: camera projected UVs, oriented
ellipsoids for the fingers that press the ball, and spherical caps for the
eyelids.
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
    """Accumulates many small parts into a single mesh object."""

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
    ellipsoid maths in :mod:`snowlib.fur` valid in world space.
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


def oriented_ellipsoid(
    name: str,
    center: Vec3,
    axes: Vec3,
    material: bpy.types.Material | None = None,
    segments: int = 28,
    rings: int = 16,
    basis: Matrix | None = None,
) -> bpy.types.Object:
    """An ellipsoid whose local axes are given explicitly.

    The fingers that press the ball need to lie along the ball's surface,
    which no Euler triple expresses cleanly, so the basis is built from the
    surface normal and the tangent instead.
    """
    obj = ellipsoid(name, (0.0, 0.0, 0.0), axes, material, segments, rings)
    if basis is not None:
        obj.matrix_world = Matrix.Translation(Vector(center)) @ basis.to_4x4()
    else:
        obj.location = center
    return obj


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


def poly_tube(
    name: str,
    points: Sequence[Vec3],
    radius: float,
    material: bpy.types.Material | None = None,
    bevel_resolution: int = 3,
    smooth: bool = True,
) -> bpy.types.Object:
    """A round tube swept along a poly-line; used for whiskers and the curl."""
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


def spherical_cap(
    name: str,
    center: Vec3,
    radius: float,
    half_angle: float,
    material: bpy.types.Material | None = None,
    segments: int = 32,
    rings: int = 8,
    direction: Vec3 = (0.0, -1.0, 0.0),
) -> bpy.types.Object:
    """A cap of a sphere, used for the eyelid that closes over the eye.

    The cap opens towards ``direction``; rotating the object about its own
    horizontal axis swings the lid down over the eyeball.
    """
    axis = Vector(direction).normalized()
    helper = Vector((0.0, 0.0, 1.0))
    if abs(axis.dot(helper)) > 0.95:
        helper = Vector((1.0, 0.0, 0.0))
    right = axis.cross(helper).normalized()
    up = right.cross(axis).normalized()

    verts: list[tuple[float, float, float]] = []
    rings_count = rings
    for row in range(rings_count):
        theta = half_angle * (row / max(1, rings_count - 1))
        ring_radius = radius * math.sin(theta)
        ring_z = radius * math.cos(theta)
        for index in range(segments):
            angle = TAU * index / segments
            point = (
                axis * ring_z
                + right * (ring_radius * math.cos(angle))
                + up * (ring_radius * math.sin(angle))
            )
            verts.append((point.x, point.y, point.z))
    faces: list[tuple[int, ...]] = []
    for row in range(rings_count - 1):
        base = row * segments
        nxt = base + segments
        for index in range(segments):
            index_next = (index + 1) % segments
            faces.append((base + index, base + index_next, nxt + index_next, nxt + index))
    # Close the rim so the lid has thickness when it is seen edge on.
    rim_base = (rings_count - 1) * segments
    inner_base = len(verts)
    rim = []
    for index in range(segments):
        angle = TAU * index / segments
        point = (
            axis * (radius * math.cos(half_angle))
            + right * (radius * math.sin(half_angle) * math.cos(angle))
            + up * (radius * math.sin(half_angle) * math.sin(angle))
        )
        rim.append((point.x, point.y, point.z))
    thickness = radius * 0.10
    for point in rim:
        verts.append((point[0] - axis.x * thickness, point[1] - axis.y * thickness, point[2] - axis.z * thickness))
    inner_rings = 3
    for row in range(inner_rings):
        theta = half_angle * (1.0 - row / inner_rings)
        ring_radius = (radius - thickness) * math.sin(theta)
        ring_z = (radius - thickness) * math.cos(theta)
        for index in range(segments):
            angle = TAU * index / segments
            point = (
                axis * ring_z
                + right * (ring_radius * math.cos(angle))
                + up * (ring_radius * math.sin(angle))
            )
            verts.append((point.x, point.y, point.z))
    for index in range(segments):
        index_next = (index + 1) % segments
        faces.append((rim_base + index, rim_base + index_next, inner_base + index_next, inner_base + index))
    for row in range(inner_rings - 1):
        base = inner_base + row * segments
        nxt = base + segments
        for index in range(segments):
            index_next = (index + 1) % segments
            faces.append((base + index, nxt + index, nxt + index_next, base + index_next))

    obj = mesh_object(name, verts, faces, material, True)
    obj.location = center
    return obj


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

    ``rings`` holds ``(z, half_width_x, half_depth_y, centre_y)``.  The
    profile carries the pear shaped body into the wide head without a neck,
    so the silhouette never reads as a stack of spheres.

    ``bumps`` displaces the surface along its own normal and is how the
    cheek pouches, the eye sockets, the muzzle and the jaw are shaped
    directly into the same continuous surface.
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
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        count = len(mesh.vertices)
        # The buffers are read as 32 bit, which is what the attributes hold,
        # and then widened for the maths.
        coords = np.empty(count * 3, dtype=np.float32)
        mesh.vertices.foreach_get("co", coords)
        coords = coords.reshape(-1, 3).astype(np.float64)
        normals = np.empty(count * 3, dtype=np.float32)
        mesh.vertex_normals.foreach_get("vector", normals)
        normals = normals.reshape(-1, 3).astype(np.float64)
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


def apply_bumps(
    obj: bpy.types.Object,
    bumps: Sequence[tuple[Sequence[float], Sequence[float], float]],
) -> None:
    """Sculpt into a finished surface.

    The bumps are applied after the subdivision, so a cheek or an eye
    socket keeps its shape instead of being smoothed away again.
    """
    _apply_bumps(obj, bumps)


def subdivide(obj: bpy.types.Object, levels: int = 1) -> bpy.types.Object:
    """Add a subdivision surface and bake it into the mesh."""
    modifier = obj.modifiers.new("soften", "SUBSURF")
    modifier.levels = levels
    modifier.render_levels = levels
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    obj.select_set(False)
    return obj


def spherical_uv(obj: bpy.types.Object, name: str = "UVMap") -> None:
    """Give a sphere its equirectangular UVs, from the vertex positions."""
    mesh = obj.data
    uv_layer = mesh.uv_layers.get(name)
    if uv_layer is None:
        uv_layer = mesh.uv_layers.new(name=name)
    coords = np.empty(len(mesh.vertices) * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", coords)
    coords = coords.reshape(-1, 3)
    radius = float(np.max(np.linalg.norm(coords, axis=1))) or 1.0
    u = (np.arctan2(coords[:, 1], coords[:, 0]) / math.tau) % 1.0
    v = (coords[:, 2] / radius + 1.0) * 0.5
    for loop in mesh.loops:
        index = loop.vertex_index
        uv_layer.data[loop.index].uv = (float(u[index]), float(v[index]))
    mesh.update()



def local_matrix(obj: bpy.types.Object) -> Matrix:
    """The object's own transform, computed directly from its channels."""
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


def bone_parent(child: bpy.types.Object, armature: bpy.types.Object, bone: str) -> None:
    """Attach an object to one bone, keeping its world transform."""
    child.parent = armature
    child.parent_type = "BONE"
    child.parent_bone = bone
    bpy.context.view_layer.update()
    world = child.matrix_world.copy()
    child.matrix_world = world


def look_at(obj: bpy.types.Object, target: Sequence[float]) -> None:
    """Aim an object's -Z axis at ``target``."""
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def camera_projected_uv(
    obj: bpy.types.Object,
    camera: bpy.types.Object,
    scene: bpy.types.Scene,
    name: str = "Projected",
) -> None:
    """Give every loop the screen position of its vertex, as a UV.

    This is the photographic projection: the mesh is unwrapped by the camera
    that renders it, so an image of the reference frame lands on the surface
    exactly where it was photographed.  It works in background mode, which
    the image editor projection operator does not.
    """
    from bpy_extras.object_utils import world_to_camera_view

    mesh = obj.data
    uv_layer = mesh.uv_layers.get(name)
    if uv_layer is None:
        uv_layer = mesh.uv_layers.new(name=name)
    matrix = obj.matrix_world
    coords = np.empty(len(mesh.vertices) * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", coords)
    coords = coords.reshape(-1, 3)
    projected = np.empty((len(coords), 2), dtype=np.float64)
    for index, vertex in enumerate(coords):
        world = matrix @ Vector(vertex.tolist())
        point = world_to_camera_view(scene, camera, world)
        projected[index] = (point.x, point.y)
    for loop in mesh.loops:
        uv_layer.data[loop.index].uv = (
            float(projected[loop.vertex_index, 0]),
            float(projected[loop.vertex_index, 1]),
        )
    mesh.update()


def evaluate_mesh(obj: bpy.types.Object) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vertices, normals and triangle indices of an object's evaluated mesh."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        count = len(mesh.vertices)
        # The buffers are read as 32 bit, which is what the attributes hold,
        # and then widened for the maths.
        coords = np.empty(count * 3, dtype=np.float32)
        mesh.vertices.foreach_get("co", coords)
        coords = coords.reshape(-1, 3).astype(np.float64)
        normals = np.empty(count * 3, dtype=np.float32)
        mesh.vertex_normals.foreach_get("vector", normals)
        normals = normals.reshape(-1, 3).astype(np.float64)
        mesh.calc_loop_triangles()
        triangles = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
        mesh.loop_triangles.foreach_get("vertices", triangles)
        triangles = triangles.reshape(-1, 3)
    finally:
        evaluated.to_mesh_clear()
    matrix = np.array(world_matrix(obj), dtype=np.float64)
    basis = matrix[:3, :3]
    coords = coords @ basis.T + matrix[:3, 3]
    normals = normals @ basis.T
    length = np.linalg.norm(normals, axis=1, keepdims=True) + 1e-12
    normals = normals / length
    return coords, normals, triangles


def remap_uv_into_box(
    obj: bpy.types.Object,
    box: Sequence[float],
) -> None:
    """Squeeze a mesh's UVs into a rectangle of the texture.

    The rectangle is given as ``(u0, v0, u1, v1)`` with v measured from
    the bottom, the way Blender stores UVs.  The arm is photographed from
    the plate, but only a clean patch of blue and white pile is used, so
    the arm's own projection is moved into that patch and keeps its
    detail rather than picking up the paws or the room.
    """
    u0, v0, u1, v1 = box
    mesh = obj.data
    layer = mesh.uv_layers.active
    if layer is None:
        return
    us = [layer.data[loop.index].uv[0] for loop in mesh.loops]
    vs = [layer.data[loop.index].uv[1] for loop in mesh.loops]
    if not us:
        return
    min_u, max_u = min(us), max(us)
    min_v, max_v = min(vs), max(vs)
    span_u = max(max_u - min_u, 1e-6)
    span_v = max(max_v - min_v, 1e-6)
    for loop in mesh.loops:
        uv = layer.data[loop.index].uv
        u = u0 + (uv[0] - min_u) / span_u * (u1 - u0)
        v = v0 + (uv[1] - min_v) / span_v * (v1 - v0)
        layer.data[loop.index].uv = (u, v)
    mesh.update()


def apply_modifiers(obj: bpy.types.Object, keep: Sequence[str] = ()) -> bpy.types.Object:
    """Bake every modifier except the ones named in ``keep``."""
    bpy.context.view_layer.objects.active = obj
    for name in [m.name for m in obj.modifiers if m.name not in keep]:
        try:
            bpy.ops.object.modifier_apply(modifier=name)
        except RuntimeError as error:
            print(f"MODIFIER SKIP {obj.name}.{name}: {error}", flush=True)
    return obj


def ray_surface(
    obj: bpy.types.Object,
    origin: Sequence[float],
    direction: Sequence[float],
    update: bool = True,
) -> tuple[Vector | None, Vector | None]:
    """Cast at one object and return the hit point and the normal.

    Features are placed by casting at the finished surface rather than by
    guessing coordinates, so they sit on the mesh wherever sculpting moved
    it.  The cast is made against this object alone: a scene wide cast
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
            f"direction={tuple(round(v, 3) for v in direction)}",
            flush=True,
        )
        return None, None
    world_location = obj.matrix_world @ location
    world_normal = (obj.matrix_world.inverted().to_3x3().transposed() @ normal).normalized()
    return world_location, world_normal


def set_constant_interpolation(id_block: bpy.types.ID, data_path: str) -> None:
    """Force CONSTANT interpolation on every fcurve touching ``data_path``."""
    animation = getattr(id_block, "animation_data", None)
    if animation is None or animation.action is None:
        return
    for fcurve in animation.action.fcurves:
        if fcurve.data_path == data_path:
            for key in fcurve.keyframe_points:
                key.interpolation = "CONSTANT"
