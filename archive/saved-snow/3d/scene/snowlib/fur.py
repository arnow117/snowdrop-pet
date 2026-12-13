"""Fur built from Blender 4.x hair curves.

The fur is written straight into a ``bpy.data.hair_curves`` data-block as
explicit control points. That keeps the .blend self contained (no particle
caches to ship), makes every strand reproducible from a seed, and lets
Cycles treat the coat as real curve geometry rather than texture cards.
"""

from __future__ import annotations

import math
from typing import Callable, Sequence

import bpy
import numpy as np

from . import config, geom

Vec3 = tuple[float, float, float]

# Height and slide profiles of a strand, from root to tip.
STRAIGHT_HEIGHTS = np.array([0.0, 0.34, 0.66, 0.88, 1.0])
STRAIGHT_SLIDES = np.array([0.0, 0.10, 0.34, 0.60, 0.80])
CURL_HEIGHTS = np.array([0.0, 0.46, 0.86, 1.02, 0.94])
CURL_SLIDES = np.array([0.0, 0.06, 0.28, 0.66, 1.05])


def sample_surface(
    obj: bpy.types.Object,
    count: int,
    seed: int = 0,
    exclude_spheres: Sequence[tuple[Vec3, float]] = (),
    region_mask: Callable[[np.ndarray], np.ndarray] | None = None,
    exclude_lambdas: Sequence[Callable[[np.ndarray], np.ndarray]] = (),
) -> tuple[np.ndarray, np.ndarray]:
    """Sample area-weighted points and normals on an object's evaluated mesh.

    ``exclude_spheres`` removes samples that fall inside other parts of the
    character, which is what keeps fur from sprouting through the eyes,
    the muzzle or the ball it is holding. ``region_mask`` keeps only the
    samples the caller is interested in, and ``exclude_lambdas`` are custom
    keep-masks used where a sphere is too blunt a tool.
    """
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        vertex_count = len(mesh.vertices)
        coords = np.zeros(vertex_count * 3, dtype=np.float64)
        mesh.vertices.foreach_get("co", coords)
        coords = coords.reshape(-1, 3)
        mesh.calc_loop_triangles()
        triangles = np.zeros(len(mesh.loop_triangles) * 3, dtype=np.int32)
        mesh.loop_triangles.foreach_get("vertices", triangles)
        triangles = triangles.reshape(-1, 3)
    finally:
        evaluated.to_mesh_clear()

    matrix = np.array(geom.world_matrix(obj), dtype=np.float64)
    basis = matrix[:3, :3]
    if not np.isfinite(matrix).all():
        raise ValueError(f"fur source '{obj.name}' has a non finite world matrix")
    with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
        coords = coords @ basis.T + matrix[:3, 3]
    if not np.isfinite(coords).all():
        raise ValueError(f"fur source '{obj.name}' has non finite vertex coordinates")

    corner_a = coords[triangles[:, 0]]
    corner_b = coords[triangles[:, 1]]
    corner_c = coords[triangles[:, 2]]
    face_normals = np.cross(corner_b - corner_a, corner_c - corner_a)
    areas = 0.5 * np.linalg.norm(face_normals, axis=1)
    face_normals = face_normals / (np.linalg.norm(face_normals, axis=1, keepdims=True) + 1e-12)

    # The corners are already in world space, so these normals are too and
    # must not be rotated again.
    vertex_normals = np.zeros_like(coords)
    for corner in range(3):
        np.add.at(vertex_normals, triangles[:, corner], face_normals * areas[:, None])
    vertex_normals /= np.linalg.norm(vertex_normals, axis=1, keepdims=True) + 1e-12

    rng = np.random.default_rng(seed)
    cumulative = np.cumsum(areas)
    total = cumulative[-1]
    picks = np.clip(np.searchsorted(cumulative, rng.random(count) * total), 0, len(areas) - 1)

    u = rng.random(count)
    v = rng.random(count)
    fold = (u + v) > 1.0
    u = np.where(fold, 1.0 - u, u)
    v = np.where(fold, 1.0 - v, v)
    points = (
        corner_a[picks]
        + u[:, None] * (corner_b[picks] - corner_a[picks])
        + v[:, None] * (corner_c[picks] - corner_a[picks])
    )
    normals = (
        vertex_normals[triangles[picks, 0]] * (1.0 - u - v)[:, None]
        + vertex_normals[triangles[picks, 1]] * u[:, None]
        + vertex_normals[triangles[picks, 2]] * v[:, None]
    )
    normals /= np.linalg.norm(normals, axis=1, keepdims=True) + 1e-12

    if exclude_spheres:
        keep = np.ones(len(points), dtype=bool)
        for center, radius in exclude_spheres:
            delta = points - np.asarray(center, dtype=np.float64)
            keep &= np.linalg.norm(delta, axis=1) > radius
        points, normals = points[keep], normals[keep]
    if region_mask is not None:
        keep = np.asarray(region_mask(points), dtype=bool)
        points, normals = points[keep], normals[keep]
    for keep_rule in exclude_lambdas:
        keep = np.asarray(keep_rule(points), dtype=bool)
        points, normals = points[keep], normals[keep]
    return points, normals


def build_fur(
    name: str,
    source: bpy.types.Object,
    material: bpy.types.Material,
    count: int,
    length: float,
    seed: int = 0,
    length_jitter: float = 0.45,
    flow: Vec3 = (0.0, 0.0, -1.0),
    flow_strength: float = 0.35,
    root_offset: float = 0.006,
    thickness: float = 1.0,
    exclude_spheres: Sequence[tuple[Vec3, float]] = (),
    curl: bool = False,
    curl_strength: float = 0.75,
    points_per_strand: int = 0,
    region_mask: Callable[[np.ndarray], np.ndarray] | None = None,
    exclude_lambdas: Sequence[Callable[[np.ndarray], np.ndarray]] = (),
) -> bpy.types.Object:
    """Grow a coat of tapered strands over ``source``.

    Each strand rises along the surface normal and then combs sideways,
    with a per-strand random azimuth so the coat never looks combed.
    """
    sample_count = int(count * 1.4) + 32
    points, normals = sample_surface(
        source, sample_count, seed, exclude_spheres, region_mask, exclude_lambdas
    )
    if len(points) == 0:
        raise ValueError(f"fur '{name}' produced no samples")
    if not np.isfinite(points).all() or not np.isfinite(normals).all():
        raise ValueError(f"fur '{name}' sampled non finite geometry from '{source.name}'")

    rng = np.random.default_rng(seed + 977)
    random_vector = rng.normal(size=(len(points), 3))
    random_vector -= normals * np.sum(random_vector * normals, axis=1, keepdims=True)
    random_vector /= np.linalg.norm(random_vector, axis=1, keepdims=True) + 1e-12

    flow_vector = np.asarray(flow, dtype=np.float64)
    # numpy 1.26 on this build reports stale BLAS FPU status flags for
    # ordinary finite matmuls (divide by zero / overflow / invalid), even
    # though the result is finite. The explicit finiteness checks above and
    # below are the real guard, so the spurious flags are muted here.
    with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
        flow_tangent = flow_vector[None, :] - normals * (normals @ flow_vector)[:, None]
    flow_length = np.linalg.norm(flow_tangent, axis=1, keepdims=True)  # (N, 1)
    flow_direction = np.where(flow_length > 1e-6, flow_tangent / (flow_length + 1e-12), random_vector)
    # flow_length is already (N, 1); adding another axis here would broadcast
    # the (N, 3) direction vectors into an (N, N, 3) array.
    blend = np.where(flow_length > 1e-6, flow_strength, 0.0)  # (N, 1)
    blend = blend * rng.uniform(0.35, 1.0, size=(len(points), 1))
    # Guard the broadcast shapes: an extra axis here would silently turn the
    # (N, 3) direction vectors into an (N, N, 3) array.
    strand_count = len(points)
    assert points.shape == (strand_count, 3), points.shape
    assert normals.shape == (strand_count, 3), normals.shape
    assert random_vector.shape == (strand_count, 3), random_vector.shape
    assert blend.shape == (strand_count, 1), blend.shape
    tangent = random_vector * (1.0 - blend) + flow_direction * blend
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True) + 1e-12

    lengths = length * (1.0 + rng.uniform(-length_jitter, length_jitter, size=len(points)))
    heights = CURL_HEIGHTS if curl else STRAIGHT_HEIGHTS
    slides = CURL_SLIDES if curl else STRAIGHT_SLIDES
    if curl:
        slides = slides * curl_strength
    strand_length = len(heights)
    if points_per_strand and points_per_strand != strand_length:
        raise ValueError(
            f"fur '{name}': profile has {strand_length} points, "
            f"but points_per_strand={points_per_strand}"
        )

    # (N, 1, 3) directions multiplied by (N, P, 1) per-strand scales.
    strands = (
        points[:, None, :]
        + normals[:, None, :] * (lengths[:, None] * heights[None, :])[:, :, None]
        + tangent[:, None, :] * (lengths[:, None] * slides[None, :])[:, :, None]
    )
    strands[:, 0, :] -= normals * root_offset
    strands[:, -1, :] += rng.normal(scale=1.0, size=(len(points), 3)) * (lengths[:, None] * 0.06)

    taper = np.array([1.0, 0.80, 0.55, 0.28, 0.07])[:strand_length]
    radii = (
        taper[None, :]
        * (config.FUR_ROOT_RADIUS * thickness * rng.uniform(0.75, 1.25, size=(len(points), 1)))
    )

    curve_data = bpy.data.hair_curves.new(name)
    curve_data.add_curves([strand_length] * len(points))
    curve_data.attributes["position"].data.foreach_set(
        "vector", strands.reshape(-1, 3).astype(np.float32).ravel()
    )
    radius_attribute = curve_data.attributes.new("radius", "FLOAT", "POINT")
    radius_attribute.data.foreach_set("value", radii.ravel().astype(np.float32))

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.scene.collection.objects.link(obj)
    curve_data.materials.append(material)
    return obj


def build_guard_hair(
    name: str,
    source: bpy.types.Object,
    material: bpy.types.Material,
    count: int,
    length: float,
    seed: int = 0,
    **kwargs,
) -> bpy.types.Object:
    """A sparser, lighter overcoat that catches the rim light."""
    kwargs.setdefault("length_jitter", 0.6)
    kwargs.setdefault("flow_strength", 0.2)
    obj = build_fur(name, source, material, count, length, seed=seed, **kwargs)
    return obj


def build_curl(
    name: str,
    source: bpy.types.Object,
    material: bpy.types.Material,
    count: int,
    length: float,
    seed: int = 0,
    **kwargs,
) -> bpy.types.Object:
    """A short hook of hair, used for the curl on top of the head."""
    kwargs.setdefault("curl", True)
    kwargs.setdefault("curl_strength", 0.85)
    kwargs.setdefault("flow_strength", 0.1)
    kwargs.setdefault("length_jitter", 0.3)
    return build_fur(name, source, material, count, length, seed=seed, **kwargs)
