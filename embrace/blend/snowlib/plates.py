"""Reading the reference plates.

The plates are the source of truth for the character: they carry the real
short fur, the real face and the real room.  This module loads them, splices
the two character plates into one atlas, and measures the features that the
three dimensional model has to match.

Blender's ``Image.pixels`` returns the raw buffer, so the images are read
with the colour space set to ``Non-Color`` and the sRGB decode is done here
where it can be checked.
"""

from __future__ import annotations

import math
import os
from typing import Sequence

import bpy
import numpy as np

Vec3 = tuple[float, float, float]


def srgb_to_linear(values: np.ndarray) -> np.ndarray:
    """Decode an sRGB encoded array into scene linear."""
    values = np.clip(values, 0.0, 1.0)
    return np.where(
        values <= 0.04045,
        values / 12.92,
        ((values + 0.055) / 1.055) ** 2.4,
    )


def load_plate(path: str) -> np.ndarray:
    """Load an image as an (H, W, 4) array of sRGB encoded floats."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"missing plate: {path}")
    image = bpy.data.images.load(path, check_existing=True)
    image.colorspace_settings.name = "Non-Color"
    width, height = image.size
    pixels = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    pixels = pixels.reshape(height, width, 4)
    # Blender stores the buffer bottom up; flip it so row 0 is the top.
    return pixels[::-1].copy()


def save_plate(path: str, rgba: np.ndarray) -> None:
    """Write an (H, W, 4) array of sRGB encoded floats to a PNG."""
    height, width = rgba.shape[0], rgba.shape[1]
    name = os.path.basename(path)
    image = bpy.data.images.new(name, width, height, alpha=True, float_buffer=False)
    image.colorspace_settings.name = "Non-Color"
    flipped = np.flipud(rgba.astype(np.float32))
    image.pixels.foreach_set(flipped.reshape(-1))
    image.file_format = "PNG"
    image.filepath_raw = path
    image.save()
    bpy.data.images.remove(image)


def sample_bilinear(rgba: np.ndarray, u: float, v: float) -> tuple[float, float, float]:
    """Sample an image at normalised coordinates, v measured from the top."""
    height, width = rgba.shape[0], rgba.shape[1]
    x = np.clip(u, 0.0, 1.0) * (width - 1)
    y = np.clip(v, 0.0, 1.0) * (height - 1)
    x0 = int(np.floor(x))
    y0 = int(np.floor(y))
    x1 = min(x0 + 1, width - 1)
    y1 = min(y0 + 1, height - 1)
    fx = x - x0
    fy = y - y0
    top = rgba[y0, x0, :3] * (1 - fx) + rgba[y0, x1, :3] * fx
    bottom = rgba[y1, x0, :3] * (1 - fx) + rgba[y1, x1, :3] * fx
    return tuple(float(value) for value in (top * (1 - fy) + bottom * fy).tolist())


def sample_bilinear_array(rgba: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Vectorised bilinear sample of many points at once."""
    height, width = rgba.shape[0], rgba.shape[1]
    x = np.clip(u, 0.0, 1.0) * (width - 1)
    y = np.clip(v, 0.0, 1.0) * (height - 1)
    x0 = np.floor(x).astype(np.int32)
    y0 = np.floor(y).astype(np.int32)
    x1 = np.minimum(x0 + 1, width - 1)
    y1 = np.minimum(y0 + 1, height - 1)
    fx = x - x0
    fy = y - y0
    out = np.empty((len(u), 3), dtype=np.float64)
    for channel in range(3):
        plane = rgba[:, :, channel].astype(np.float64)
        top = plane[y0, x0] * (1 - fx) + plane[y0, x1] * fx
        bottom = plane[y1, x0] * (1 - fx) + plane[y1, x1] * fx
        out[:, channel] = top * (1 - fy) + bottom * fy
    return out


def build_atlas(
    neutral: np.ndarray,
    torso: np.ndarray,
    blend_low: float,
    blend_high: float,
) -> np.ndarray:
    """Splice the torso plate into the lower part of the neutral plate.

    ``blend_low`` and ``blend_high`` are screen rows measured from the top:
    above ``blend_high`` the neutral plate wins, below ``blend_low`` the
    torso plate does.  Between them the two are mixed with a smoothstep, so
    the seam follows the jaw without a hard line.
    """
    if neutral.shape != torso.shape:
        raise ValueError(
            f"plate sizes differ: neutral {neutral.shape[:2]} torso {torso.shape[:2]}"
        )
    height = neutral.shape[0]
    rows = np.arange(height, dtype=np.float64) / max(1, height - 1)
    factor = np.clip((rows - blend_high) / max(1e-6, blend_low - blend_high), 0.0, 1.0)
    factor = factor * factor * (3.0 - 2.0 * factor)
    weight = factor[:, None, None]
    atlas = neutral.copy()
    atlas[:, :, :3] = neutral[:, :, :3] * (1.0 - weight) + torso[:, :, :3] * weight
    return atlas


def silhouette(plate: np.ndarray, room: np.ndarray, tolerance: float = 0.045) -> np.ndarray:
    """A mask of the pixels where the character differs from the empty room."""
    if plate.shape != room.shape:
        return np.zeros((plate.shape[0], plate.shape[1]), dtype=bool)
    difference = np.abs(plate[:, :, :3] - room[:, :, :3]).max(axis=2)
    return difference > tolerance


def bounding_box(mask: np.ndarray) -> tuple[float, float, float, float] | None:
    """The (u0, v0, u1, v1) bounds of a mask, v measured from the top."""
    if not mask.any():
        return None
    rows = np.where(mask.any(axis=1))[0]
    columns = np.where(mask.any(axis=0))[0]
    height, width = mask.shape
    return (
        float(columns[0] / (width - 1)),
        float(rows[0] / (height - 1)),
        float(columns[-1] / (width - 1)),
        float(rows[-1] / (height - 1)),
    )


def find_dark_blobs(
    rgba: np.ndarray,
    region: tuple[float, float, float, float],
    threshold: float = 0.34,
    minimum_pixels: int = 60,
) -> list[dict[str, float]]:
    """Find the dark round blobs inside a region, largest first.

    The eyes are the only very dark shapes on the face, so thresholding the
    luminance and grouping what is left gives the eye centres and their
    radii without any tuning.
    """
    u0, v0, u1, v1 = region
    height, width = rgba.shape[0], rgba.shape[1]
    x0, x1 = int(u0 * width), int(u1 * width)
    y0, y1 = int(v0 * height), int(v1 * height)
    luminance = rgba[:, :, :3].max(axis=2)
    mask = np.zeros((height, width), dtype=bool)
    mask[y0:y1, x0:x1] = luminance[y0:y1, x0:x1] < threshold

    blobs: list[dict[str, float]] = []
    visited = np.zeros((height, width), dtype=bool)
    for y in range(y0, y1):
        for x in range(x0, x1):
            if not mask[y, x] or visited[y, x]:
                continue
            stack = [(y, x)]
            visited[y, x] = True
            pixels: list[tuple[int, int]] = []
            while stack:
                cy, cx = stack.pop()
                pixels.append((cy, cx))
                for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                    if 0 <= ny < height and 0 <= nx < width and mask[ny, nx] and not visited[ny, nx]:
                        visited[ny, nx] = True
                        stack.append((ny, nx))
            if len(pixels) < minimum_pixels:
                continue
            ys = np.array([p[0] for p in pixels], dtype=np.float64)
            xs = np.array([p[1] for p in pixels], dtype=np.float64)
            radius = math.sqrt(len(pixels) / math.pi) / max(1, width - 1)
            span_x = max(1.0, (xs.max() - xs.min()) / max(1, width - 1))
            span_y = max(1.0, (ys.max() - ys.min()) / max(1, height - 1))
            blobs.append(
                {
                    "u": float(xs.mean() / (width - 1)),
                    "v": float(ys.mean() / (height - 1)),
                    "radius": float(radius),
                    "pixels": float(len(pixels)),
                    "aspect": float(span_x / span_y),
                }
            )
    blobs.sort(key=lambda blob: blob["pixels"], reverse=True)
    return blobs


def palette_samples(
    neutral: np.ndarray,
    torso: np.ndarray,
) -> dict[str, tuple[float, float, float]]:
    """The blue, cream and pink of the character, read off the plates.

    The sample points were measured on the neutral plate by eye: the blue
    is the fur on the viewer's right of the head, the pink is the tip of
    the nose, and the cream comes off the clean belly of the torso plate.
    Anything that fails its own check falls back to the hand set colour,
    because a sample that lands on the wall behind the animal would turn
    the coat grey.
    """
    samples = {
        "blue": (neutral, (0.669, 0.400), (0.455, 0.640, 0.790), "blue"),
        "cream": (torso, (0.500, 0.780), (0.930, 0.905, 0.880), "cream"),
        "pink": (neutral, (0.503, 0.489), (0.905, 0.610, 0.600), "pink"),
    }
    out: dict[str, tuple[float, float, float]] = {}
    for name, (image, point, fallback, kind) in samples.items():
        colour = sample_bilinear(image, point[0], point[1])
        if not _colour_is_sane(kind, colour):
            print(f"PALETTE FALLBACK {name} at {point} gave {colour}", flush=True)
            colour = fallback
        out[name] = colour
    return out


def _colour_is_sane(kind: str, colour: Sequence[float]) -> bool:
    """A quick check that a sample really is the colour it should be."""
    red, green, blue = (float(channel) for channel in colour[:3])
    if max(red, green, blue) < 0.12 or max(red, green, blue) > 0.99:
        return False
    if kind == "blue":
        return blue > red + 0.02 and blue > green
    if kind == "pink":
        return red > blue + 0.06 and red > 0.30
    return abs(red - green) < 0.16 and abs(green - blue) < 0.16 and red > 0.45


def colour_sampler(atlas: np.ndarray, plate_camera, fallback_cream):
    """Read a strand's colour off the reference atlas at its own root."""

    def sample(points: np.ndarray) -> np.ndarray:
        projected = []
        for point in points:
            u, v = plate_camera.to_ndc_top(point)
            projected.append((u, v))
        array = np.asarray(projected, dtype=np.float64)
        colours = sample_bilinear_array(atlas, array[:, 0], array[:, 1])
        # A strand sitting outside the plate keeps the flat coat colour
        # rather than picking up the room behind it.
        outside = (
            (array[:, 0] < 0.0)
            | (array[:, 0] > 1.0)
            | (array[:, 1] < 0.0)
            | (array[:, 1] > 1.0)
        )
        fallback = np.asarray(fallback_cream, dtype=np.float64)
        colours = np.where(outside[:, None], fallback[None, :], colours)
        linear = srgb_to_linear(colours)
        out = np.ones((len(linear), 4), dtype=np.float64)
        out[:, :3] = linear
        return out

    return sample


def pick_eyes(blobs: Sequence[dict[str, float]]) -> list[dict[str, float]]:
    """Choose the two eye blobs out of everything dark on the face.

    The eyes are the only round dark shapes there, and they sit either side
    of the middle of the face, so a blob has to be roughly circular, of the
    right size, and its partner has to be its mirror.
    """
    usable = [
        blob
        for blob in blobs
        if 0.010 <= blob["radius"] <= 0.042
        and 0.5 <= blob.get("aspect", 1.0) <= 1.9
    ]
    best: list[dict[str, float]] = []
    for first in usable:
        for second in usable:
            if second is first:
                continue
            left, right = sorted((first, second), key=lambda blob: blob["u"])
            if right["u"] - left["u"] < 0.08:
                continue
            if abs((left["u"] + right["u"]) - 1.0) > 0.14:
                continue
            if abs(left["v"] - right["v"]) > 0.06:
                continue
            pair = [left, right]
            if len(best) == 0 or pair[0]["pixels"] + pair[1]["pixels"] > (
                best[0]["pixels"] + best[1]["pixels"]
            ):
                best = pair
    if len(best) != 2:
        return []
    return best


def inpaint(rgba: np.ndarray, mask: np.ndarray, iterations: int = 260) -> np.ndarray:
    """Fill a masked patch with what surrounds it.

    The eyes are painted into the plate, and the model carries a real bead
    over the same place, so the painted eye has to go or the face ends up
    with two.  The fill is a diffusion from the edge of the patch, which
    keeps the fur's own variation instead of leaving a flat hole.

    Only the patch is worked on; the rest of the plate is copied straight
    through, so this stays quick on a 1254 square plate.
    """
    if not mask.any():
        return rgba.copy()
    rows = np.where(mask.any(axis=1))[0]
    columns = np.where(mask.any(axis=0))[0]
    margin = 12
    y0 = max(0, int(rows[0]) - margin)
    y1 = min(mask.shape[0], int(rows[-1]) + margin + 1)
    x0 = max(0, int(columns[0]) - margin)
    x1 = min(mask.shape[1], int(columns[-1]) + margin + 1)

    patch = rgba[y0:y1, x0:x1, :3].astype(np.float64).copy()
    patch_mask = mask[y0:y1, x0:x1]
    height, width = patch_mask.shape
    valid = ~patch_mask

    for _ in range(iterations):
        if valid.all():
            break
        total = np.zeros_like(patch)
        count = np.zeros((height, width), dtype=np.float64)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            shifted = np.roll(np.roll(patch, dy, axis=0), dx, axis=1)
            neighbour = np.roll(np.roll(valid, dy, axis=0), dx, axis=1)
            total += shifted * neighbour[:, :, None]
            count += neighbour
        fillable = (~valid) & (count > 0)
        if not fillable.any():
            break
        patch[fillable] = total[fillable] / count[fillable][:, None]
        valid = valid | fillable

    out = rgba.copy()
    out[y0:y1, x0:x1, :3] = patch
    return out


def disc_mask(shape: tuple[int, int], centre: tuple[float, float], radius: float) -> np.ndarray:
    """A soft edged disc, in frame coordinates with v from the top."""
    height, width = shape
    ys = np.arange(height, dtype=np.float64)[:, None]
    xs = np.arange(width, dtype=np.float64)[None, :]
    distance = np.sqrt(
        ((xs / (width - 1)) - centre[0]) ** 2 + ((ys / (height - 1)) - centre[1]) ** 2
    )
    return distance <= radius


def build_ball_texture(
    path: str,
    palette: Sequence[tuple[float, float, float]],
    direction: Sequence[float],
    scale: float,
    offset: float,
    size: int = 512,
) -> np.ndarray:
    """Write the ball's stripe texture in its own spherical coordinates.

    The bands are planes cutting through the ball, so they are straight in
    world space but curved on the sphere.  Working the band value out per
    texel keeps them straight, and because the texture is in the ball's own
    UVs the stripes turn with the ball, in Blender and in the browser.
    """
    direction_array = np.asarray(direction, dtype=np.float64)
    direction_array /= np.linalg.norm(direction_array)
    u = (np.arange(size, dtype=np.float64) + 0.5) / size
    v = (np.arange(size, dtype=np.float64) + 0.5) / size
    phi = u[None, :] * math.tau
    theta = (1.0 - v[:, None]) * math.pi
    sin_theta = np.sin(theta)
    px = sin_theta * np.cos(phi)
    py = sin_theta * np.sin(phi)
    pz = np.cos(theta) * np.ones_like(phi)
    band = (px * direction_array[0] + py * direction_array[1] + pz * direction_array[2])
    band = band * scale + offset
    index = np.floor(band * len(palette)).astype(np.int32) % len(palette)

    colours = np.asarray(palette, dtype=np.float64)[index]
    # A soft dark line along each seam reads as the join between the wound
    # bands of a knitted ball.
    fraction = np.abs(band * len(palette) - np.round(band * len(palette)))
    shade = 1.0 - 0.16 * np.clip(1.0 - fraction * 3.2, 0.0, 1.0)
    colours = colours * shade[:, :, None]

    rgba = np.ones((size, size, 4), dtype=np.float64)
    rgba[:, :, :3] = np.clip(colours, 0.0, 1.0)
    save_plate(path, rgba)
    return rgba
