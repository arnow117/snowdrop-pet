"""Fur built from Blender 4.x hair curves.

The fur is written straight into a ``bpy.data.hair_curves`` data-block as
explicit control points.  That keeps the .blend self contained (no particle
caches to ship), makes every strand reproducible from a seed, and lets
Cycles treat the coat as real curve geometry rather than texture cards.

The strand colours are read off the reference atlas at the strand's own
root, so the coat carries the photograph's own blue and cream split instead
of a guessed at gradient.  The browser cannot read hair curves, so the same
sampler also produces a ribbon version of a thinner coat.
"""

from __future__ import annotations

import math
from typing import Callable, Sequence

import bpy
import numpy as np

from . import geom

Vec3 = tuple[float, float, float]

# Height and slide profiles of a strand, from root to tip.
STRAIGHT_HEIGHTS = np.array([0.0, 0.34, 0.66, 0.88, 1.0])
STRAIGHT_SLIDES = np.array([0.0, 0.10, 0.34, 0.60, 0.80])
CURL_HEIGHTS = np.array([0.0, 0.46, 0.86, 1.02, 0.94])
CURL_SLIDES = np.array([0.0, 0.06, 0.28, 0.66, 1.05])


def _smooth_flow_noise(
    points: np.ndarray, seed: int, scale: float, octaves: int = 3
) -> np.ndarray:
    """A smooth vector field over the surface.

    Sampling the same field at every root is what makes neighbouring strands
    lie in the same direction, so the coat falls in locks instead of
    scattering in every direction at random.
    """
    rng = np.random.default_rng(seed)
    total = np.zeros_like(points)
    amplitude = 1.0
    frequency = scale
    for _ in range(octaves):
        direction = rng.normal(size=3)
        direction /= np.linalg.norm(direction)
        phase = rng.uniform(0.0, math.tau)
        total += amplitude * np.sin(points @ direction * frequency + phase)[:, None] * direction
        amplitude *= 0.52
        frequency *= 2.15
    return total


def sample_surface(
    obj: bpy.types.Object,
    count: int,
    seed: int = 0,
    exclude_spheres: Sequence[tuple[Vec3, float]] = (),
    region_mask: Callable[[np.ndarray], np.ndarray] | None = None,
    exclude_lambdas: Sequence[Callable[[np.ndarray], np.ndarray]] = (),
) -> tuple[np.ndarray, np.ndarray]:
    """Sample area-weighted points and normals on an object's evaluated mesh."""
    coords, normals, triangles = geom.evaluate_mesh(obj)

    corner_a = coords[triangles[:, 0]]
    corner_b = coords[triangles[:, 1]]
    corner_c = coords[triangles[:, 2]]
    face_normals = np.cross(corner_b - corner_a, corner_c - corner_a)
    areas = 0.5 * np.linalg.norm(face_normals, axis=1)
    face_normals = face_normals / (np.linalg.norm(face_normals, axis=1, keepdims=True) + 1e-12)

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


def _strand_geometry(
    points: np.ndarray,
    normals: np.ndarray,
    length: float,
    seed: int,
    flow: Vec3,
    flow_strength: float,
    flow_center: Vec3 | None,
    flow_outward: float,
    noise_scale: float,
    noise_strength: float,
    length_jitter: float,
    curl: bool,
    curl_strength: float,
    root_offset: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Return the control points and the tangents of every strand."""
    rng = np.random.default_rng(seed + 977)
    flow_vector = np.asarray(flow, dtype=np.float64)
    down_tangent = flow_vector[None, :] - normals * (normals @ flow_vector)[:, None]
    down_length = np.linalg.norm(down_tangent, axis=1, keepdims=True)
    down_tangent = np.where(down_length > 1e-6, down_tangent / (down_length + 1e-12), 0.0)

    if flow_center is not None:
        outward = points - np.asarray(flow_center, dtype=np.float64)[None, :]
        outward -= normals * np.sum(outward * normals, axis=1, keepdims=True)
        outward_length = np.linalg.norm(outward, axis=1, keepdims=True)
        outward = np.where(outward_length > 1e-6, outward / (outward_length + 1e-12), 0.0)
    else:
        outward = np.zeros_like(down_tangent)

    base = down_tangent * (1.0 - flow_outward) + outward * flow_outward
    base_length = np.linalg.norm(base, axis=1, keepdims=True)
    base = np.where(base_length > 1e-6, base / (base_length + 1e-12), down_tangent)

    if noise_scale > 0.0:
        field = _smooth_flow_noise(points, seed + 411, noise_scale)
        field -= normals * np.sum(field * normals, axis=1, keepdims=True)
        field_length = np.linalg.norm(field, axis=1, keepdims=True)
        field = np.where(field_length > 1e-6, field / (field_length + 1e-12), 0.0)
        base = base * (1.0 - noise_strength) + field * noise_strength
        base_length = np.linalg.norm(base, axis=1, keepdims=True)
        base = np.where(base_length > 1e-6, base / (base_length + 1e-12), down_tangent)

    random_vector = rng.normal(size=(len(points), 3))
    random_vector -= normals * np.sum(random_vector * normals, axis=1, keepdims=True)
    random_vector /= np.linalg.norm(random_vector, axis=1, keepdims=True) + 1e-12

    with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
        blend = np.full((len(points), 1), flow_strength) * rng.uniform(0.88, 1.0, size=(len(points), 1))
        tangent = random_vector * (1.0 - blend) + base * blend
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True) + 1e-12

    lengths = length * (1.0 + rng.uniform(-length_jitter, length_jitter, size=len(points)))
    heights = CURL_HEIGHTS if curl else STRAIGHT_HEIGHTS
    slides = CURL_SLIDES if curl else STRAIGHT_SLIDES
    if curl:
        slides = slides * curl_strength
    strand_length = len(heights)

    strands = (
        points[:, None, :]
        + normals[:, None, :] * (lengths[:, None] * heights[None, :])[:, :, None]
        + tangent[:, None, :] * (lengths[:, None] * slides[None, :])[:, :, None]
    )
    strands[:, 0, :] -= normals * root_offset
    strands[:, -1, :] += rng.normal(scale=1.0, size=(len(points), 3)) * (lengths[:, None] * 0.06)
    return strands, tangent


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
    flow_center: Vec3 | None = None,
    flow_outward: float = 0.0,
    noise_scale: float = 0.0,
    noise_strength: float = 0.35,
    root_offset: float = 0.006,
    thickness: float = 1.0,
    exclude_spheres: Sequence[tuple[Vec3, float]] = (),
    curl: bool = False,
    curl_strength: float = 0.75,
    region_mask: Callable[[np.ndarray], np.ndarray] | None = None,
    exclude_lambdas: Sequence[Callable[[np.ndarray], np.ndarray]] = (),
    exclude_ellipsoids: Sequence[tuple[Sequence[float], Sequence[float]]] = (),
    colour_sampler: Callable[[np.ndarray], np.ndarray] | None = None,
    colour_override: Sequence[float] | None = None,
) -> bpy.types.Object:
    """Grow a coat of tapered strands over ``source``.

    ``colour_sampler`` is handed the strand roots in world space and
    returns one linear RGBA row per strand.  It is written to the curve as
    a colour attribute, so the coat carries the reference atlas's own
    colours rather than a guessed at gradient.
    """
    sample_count = int(count) + 64
    points, normals = sample_surface(
        source, sample_count, seed, exclude_spheres, region_mask, exclude_lambdas
    )
    if exclude_ellipsoids:
        keep = np.ones(len(points), dtype=bool)
        for centre, radii in exclude_ellipsoids:
            delta = points - np.asarray(centre, dtype=np.float64)
            distance = np.sum((delta / np.asarray(radii, dtype=np.float64)) ** 2, axis=1)
            keep &= distance > 1.0
        points, normals = points[keep], normals[keep]
    if len(points) == 0:
        raise ValueError(f"fur '{name}' produced no samples")
    if not np.isfinite(points).all() or not np.isfinite(normals).all():
        raise ValueError(f"fur '{name}' sampled non finite geometry from '{source.name}'")

    strands, _ = _strand_geometry(
        points, normals, length, seed, flow, flow_strength, flow_center,
        flow_outward, noise_scale, noise_strength, length_jitter, curl,
        curl_strength, root_offset,
    )
    strand_length = strands.shape[1]

    rng = np.random.default_rng(seed + 31)
    taper = np.array([1.0, 0.80, 0.55, 0.28, 0.07])[:strand_length]
    radii = (
        taper[None, :]
        * (0.0022 * thickness * rng.uniform(0.75, 1.25, size=(len(points), 1)))
    )

    curve_data = bpy.data.hair_curves.new(name)
    curve_data.add_curves([strand_length] * len(points))
    curve_data.attributes["position"].data.foreach_set(
        "vector", strands.reshape(-1, 3).astype(np.float32).ravel()
    )
    radius_attribute = curve_data.attributes.new("radius", "FLOAT", "POINT")
    radius_attribute.data.foreach_set("value", radii.ravel().astype(np.float32))
    if colour_sampler is not None or colour_override is not None:
        if colour_override is not None:
            colors = np.tile(
                np.asarray(colour_override, dtype=np.float64)[None, :], (len(points), 1)
            )
        else:
            colors = colour_sampler(points)
        if len(colors) != len(points):
            raise ValueError(
                f"fur '{name}': {len(colors)} colours for {len(points)} strands"
            )
        colour_attribute = curve_data.attributes.new("fur_tint", "FLOAT_COLOR", "POINT")
        expanded = np.repeat(colors[:, None, :], strand_length, axis=1)
        colour_attribute.data.foreach_set(
            "color", np.ascontiguousarray(expanded, dtype=np.float32).ravel()
        )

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
    return build_fur(name, source, material, count, length, seed=seed, **kwargs)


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


def build_web_fur(
    name: str,
    source: bpy.types.Object,
    count: int,
    length: float,
    seed: int = 0,
    flow: Vec3 = (0.0, 0.0, -1.0),
    flow_strength: float = 0.35,
    flow_center: Vec3 | None = None,
    flow_outward: float = 0.0,
    noise_scale: float = 0.0,
    noise_strength: float = 0.35,
    root_offset: float = 0.006,
    exclude_spheres: Sequence[tuple[Vec3, float]] = (),
    exclude_ellipsoids: Sequence[tuple[Sequence[float], Sequence[float]]] = (),
    colour_sampler: Callable[[np.ndarray], np.ndarray] | None = None,
    segments: int = 4,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray | None]:
    """A ribbon coat for the browser.

    Hair curves cannot travel in a glTF file, so the same sampling produces
    a tapered ribbon per strand: two triangles a segment, turned to face the
    camera as best it can.  It is cheap, it keeps the fuzzy silhouette, and
    the strand colours are the same ones the Cycles coat uses.
    """
    points, normals = sample_surface(source, count + 64, seed, exclude_spheres)
    if exclude_ellipsoids:
        keep = np.ones(len(points), dtype=bool)
        for centre, radii in exclude_ellipsoids:
            delta = points - np.asarray(centre, dtype=np.float64)
            distance = np.sum((delta / np.asarray(radii, dtype=np.float64)) ** 2, axis=1)
            keep &= distance > 1.0
        points, normals = points[keep], normals[keep]
    if len(points) == 0:
        raise ValueError(f"web fur '{name}' produced no samples")

    strands, tangent = _strand_geometry(
        points, normals, length, seed, flow, flow_strength, flow_center,
        flow_outward, noise_scale, noise_strength, 0.45, False, 0.75, root_offset,
    )
    rng = np.random.default_rng(seed + 57)
    # The ribbon is widened across the strand, and turned by a random roll
    # so the coat does not read as a set of aligned cards.
    roll = rng.uniform(0.0, math.tau, size=len(points))
    width = length * 0.30
    side = np.cross(tangent, normals)
    side_length = np.linalg.norm(side, axis=1, keepdims=True) + 1e-12
    side = side / side_length
    up = np.cross(side, tangent)
    side = side * np.cos(roll)[:, None] + up * np.sin(roll)[:, None]

    heights = STRAIGHT_HEIGHTS[:segments]
    strand_count, segment_count = strands.shape[0], strands.shape[1]
    verts = np.empty((strand_count, segment_count, 2, 3), dtype=np.float64)
    taper = np.linspace(1.0, 0.12, segment_count)[None, :, None]
    verts[:, :, 0, :] = strands - side[:, None, :] * (width * taper)
    verts[:, :, 1, :] = strands + side[:, None, :] * (width * taper)
    verts = verts.reshape(-1, 3)

    faces: list[tuple[int, int, int, int]] = []
    for strand in range(strand_count):
        base = strand * segment_count * 2
        for index in range(segment_count - 1):
            a = base + index * 2
            faces.append((a, a + 1, a + 3, a + 2))
    indices = np.array(faces, dtype=np.int32).reshape(-1)

    # One normal per strand point, but the ribbon has two sides, so the
    # normal is written out twice to match the vertex count.
    normals_out = np.repeat(normals[:, None, :], segment_count, axis=1)
    normals_out = np.repeat(normals_out[:, :, None, :], 2, axis=2).reshape(-1, 3)
    colours = None
    if colour_sampler is not None:
        sampled = colour_sampler(points)
        # The ribbon has two sides, so the colour is written out twice to
        # match the vertex count.
        colours = np.repeat(sampled[:, None, :], segment_count, axis=1)
        colours = np.repeat(colours[:, :, None, :], 2, axis=2).reshape(-1, 4)
    return verts, normals_out, indices, colours
