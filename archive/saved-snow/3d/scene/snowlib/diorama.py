"""The diorama: windowsill, window, Christmas tree, lamp, mug and the night.

Everything here is modelled geometry. The background is built as real
layered depth (snow field, distant ridges, a lit village, a moon) so that
the shallow depth of field turns the village lights into real bokeh
instead of a painted backdrop.
"""

from __future__ import annotations

import math
import random
from typing import Sequence

import bpy
from mathutils import Vector

from . import config, geom, mats

Vec3 = tuple[float, float, float]


def _sprig(
    builder: geom.MeshBuilder,
    origin: Vec3,
    direction: Vec3,
    length: float,
    rng: random.Random,
    needle_materials: Sequence[int],
    min_needle: float = 0.0,
) -> None:
    """One branch of the fir: a drooping stem carrying real needles.

    ``min_needle`` sets a floor on the needle length so the narrow top
    tiers do not end up with needles too short to hide their cone.
    """
    axis = Vector(direction).normalized()
    droop = Vector((0.0, 0.0, -1.0))
    stations = 7
    points = []
    for index in range(stations):
        t = index / (stations - 1)
        points.append(Vector(origin) + axis * (length * t) + droop * (length * 0.30 * t * t))

    # Stem: a three sided prism that tapers towards the tip.
    for index in range(stations - 1):
        start, end = points[index], points[index + 1]
        radius = length * 0.055 * (1.0 - 0.75 * index / (stations - 1))
        geom.spindle(builder, tuple(start), tuple(end), radius, sides=3)

    for index in range(1, stations):
        base = points[index]
        forward = (points[min(index + 1, stations - 1)] - points[index - 1]).normalized()
        for side in (-1, 1):
            azimuth = rng.uniform(0.0, math.tau)
            helper = Vector((math.cos(azimuth), math.sin(azimuth), 0.0))
            side_vector = helper - forward * helper.dot(forward)
            if side_vector.length < 1e-5:
                side_vector = forward.cross(Vector((0.0, 0.0, 1.0)))
            side_vector.normalize()
            needle_direction = (side_vector * side * 0.85 + forward * 0.45 + droop * 0.10).normalized()
            needle_length = max(length * rng.uniform(0.22, 0.34), min_needle)
            geom.spindle(
                builder,
                tuple(base),
                tuple(base + needle_direction * needle_length),
                length * 0.021,
                sides=3,
                mat_index=rng.choice(needle_materials),
            )
            # Two shorter needles at different angles triple the density so
            # the tier cones never show through, without turning the branch
            # into a spike.
            second = (side_vector * side * 0.45 - forward * 0.30 + droop * 0.22).normalized()
            geom.spindle(
                builder,
                tuple(base),
                tuple(base + second * needle_length * 0.82),
                length * 0.014,
                sides=3,
                mat_index=rng.choice(needle_materials),
            )
            third = (side_vector * side * 0.95 + forward * 0.70 + droop * 0.05).normalized()
            geom.spindle(
                builder,
                tuple(base),
                tuple(base + third * needle_length * 0.66),
                length * 0.012,
                sides=3,
                mat_index=rng.choice(needle_materials),
            )


def build_sill(materials: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    """The deep warm wooden windowsill and the wall that holds the window."""
    created: dict[str, bpy.types.Object] = {}
    front = config.SILL_FRONT_Y
    back = config.SILL_BACK_Y
    depth = back - front
    sill = geom.box(
        "wooden windowsill",
        (0.0, (front + back) / 2.0, -0.085),
        (11.0, depth, 0.17),
        materials["wood"],
        bevel=0.016,
        segments=4,
    )
    created["sill"] = sill

    # A narrow apron under the sill gives the board a visible thickness.
    geom.box(
        "sill apron",
        (0.0, back - 0.10, -0.24),
        (11.0, 0.16, 0.18),
        materials["wood_dark"],
        bevel=0.01,
    )

    wall_y = config.WINDOW_PLANE_Y
    half = config.WINDOW_HALF_WIDTH
    top = config.WINDOW_TOP_Z
    wall = materials["wall"]
    geom.box("wall left", (-7.0, wall_y, 2.0), (10.4, 0.16, 6.0), wall, bevel=0.01)
    geom.box("wall right", (7.0, wall_y, 2.0), (10.4, 0.16, 6.0), wall, bevel=0.01)
    geom.box("wall above", (0.0, wall_y, (top + 6.0) / 2.0), (2 * half, 0.16, 6.0 - top), wall, bevel=0.01)

    frame = materials["frame"]
    geom.box("window jamb left", (-half - 0.07, wall_y - 0.10, top / 2.0), (0.14, 0.22, top + 0.1), frame, bevel=0.012)
    geom.box("window jamb right", (half + 0.07, wall_y - 0.10, top / 2.0), (0.14, 0.22, top + 0.1), frame, bevel=0.012)
    geom.box("window head rail", (0.0, wall_y - 0.10, top + 0.07), (2 * half + 0.28, 0.22, 0.14), frame, bevel=0.012)
    geom.box("window sill board", (0.0, wall_y - 0.13, 0.015), (2 * half + 0.30, 0.30, 0.05), frame, bevel=0.008)

    # No glass pane: a reflective sheet multiplied the window frame and the
    # tree into doubled silhouettes and cut the moon in half.

    snow = geom.grid_snow(
        "snow on the sill",
        (0.0, back - 0.16, 0.012),
        (7.0, 0.30, 0.02),
        materials["snow"],
        subdivisions=60,
        amplitude=0.011,
    )
    created["snow"] = snow
    for index, (x, y, w) in enumerate(
        [(-2.1, back - 0.42, 0.5), (-1.55, back - 0.30, 0.34), (1.95, back - 0.36, 0.42), (2.6, back - 0.25, 0.3)]
    ):
        geom.grid_snow(
            f"sill snow clump {index}",
            (x, y, 0.010),
            (w, 0.22, 0.02),
            materials["snow"],
            subdivisions=26,
            amplitude=0.016,
            phase=index * 1.7,
        )
    return created


def build_tree(materials: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    """A layered fir with real needles, a gold star, fairy lights and baubles."""
    created: dict[str, bpy.types.Object] = {}
    rng = random.Random(4711)
    base_x, base_y = config.TREE_POS

    geom.cylinder("tree stand", (base_x, base_y, 0.028), 0.155, 0.056, materials["wood_dark"], 24)
    geom.cylinder("tree trunk", (base_x, base_y, 0.24), 0.038, 0.44, materials["bark"], 16)

    tiers = [
        (0.26, 0.450, 0.26),
        (0.48, 0.380, 0.26),
        (0.70, 0.310, 0.25),
        (0.92, 0.240, 0.24),
        (1.13, 0.160, 0.22),
    ]
    foliage = geom.MeshBuilder()
    masses = geom.MeshBuilder()
    for tier_z, radius, height in tiers:
        # The solid core is inset and very dark: it reads as the shadow
        # inside the tree rather than as a smooth green cone.
        geom.lathe(
            masses,
            [(0.0, height), (radius * 0.62, 0.0)],
            segments=18,
            mat_index=0,
            center=(base_x, base_y, tier_z),
        )
    created["foliage_mass"] = masses.build(
        "tree foliage mass", [materials["needle_core"]], smooth=False
    )

    for tier_index, (tier_z, radius, height) in enumerate(tiers):
        # Each sprig lies along the slope of its tier cone and reaches the
        # rim, so the needles cover the surface instead of leaving smooth
        # skirts showing.
        slope = math.hypot(radius, height)
        sprig_count = 26
        for sprig_index in range(sprig_count):
            angle = math.tau * sprig_index / sprig_count + tier_index * 0.45
            fraction = 0.12 + 0.70 * (((sprig_index * 7) % sprig_count) / max(sprig_count - 1, 1))
            start_radius = radius * fraction
            surface_z = tier_z + height * (1.0 - fraction)
            direction = Vector(
                (math.cos(angle) * radius, math.sin(angle) * radius, -height)
            ).normalized()
            origin = (
                base_x + math.cos(angle) * start_radius,
                base_y + math.sin(angle) * start_radius,
                surface_z,
            )
            reach = (radius - start_radius) * slope / radius
            _sprig(foliage, origin, tuple(direction), reach, rng, (1, 2, 2, 3), radius * 0.13)
        for sprig_index in range(12):
            angle = math.tau * sprig_index / 12 + tier_index * 0.9
            direction = Vector(
                (math.cos(angle) * radius, math.sin(angle) * radius, -height * 1.5)
            ).normalized()
            origin = (
                base_x + math.cos(angle) * radius * 0.80,
                base_y + math.sin(angle) * radius * 0.80,
                tier_z + height * 0.16,
            )
            _sprig(foliage, origin, tuple(direction), slope * 0.34, rng, (1, 2, 3), radius * 0.15)
    created["needles"] = foliage.build(
        "tree needles",
        [
            materials["needle_dark"],
            materials["needle_mid"],
            materials["needle_light"],
            materials["needle_blue"],
        ],
        smooth=True,
    )

    # The leader is a cluster of needles rather than a smooth cone, so the
    # top of the tree matches the rest of it.
    for sprig_index in range(9):
        angle = math.tau * sprig_index / 9
        direction = Vector((math.cos(angle) * 0.35, math.sin(angle) * 0.35, 1.0)).normalized()
        origin = (
            base_x + math.cos(angle) * 0.035,
            base_y + math.sin(angle) * 0.035,
            1.30,
        )
        _sprig(foliage, origin, tuple(direction), 0.24, rng, (1, 2, 3), 0.030)

    star_builder = geom.MeshBuilder()
    geom.star(star_builder, (base_x, base_y, 1.60), 0.105, 0.044, 5, 0.022)
    star = star_builder.build("tree star", [materials["star"]], smooth=False)
    created["star"] = star

    # Fairy lights: a spiral of warm bulbs with a thin wire.
    bulbs = geom.MeshBuilder()
    wire_points = []
    bulb_count = 26
    for index in range(bulb_count):
        t = index / (bulb_count - 1)
        angle = t * math.tau * 3.1
        height = 0.26 + t * 1.12
        radius = 0.44 * (1.0 - (height - 0.26) / 1.12 * 0.62)
        point = (base_x + math.cos(angle) * radius, base_y + math.sin(angle) * radius, height)
        wire_points.append(point)
        geom.ellipsoid(
            f"tree bulb {index}",
            point,
            (0.014, 0.014, 0.014),
            materials["bulb"],
            12,
            6,
        )
    geom.poly_tube("tree light wire", wire_points, 0.0035, materials["wire"], bevel_resolution=2)
    created["bulbs"] = bulbs

    # Baubles in red and gold.
    bauble_specs = [
        (0.40, 0.36, 0.048, "red"),
        (2.10, 0.62, 0.042, "gold"),
        (3.60, 0.50, 0.045, "red"),
        (4.80, 0.78, 0.038, "gold"),
        (5.90, 0.58, 0.046, "red"),
        (0.90, 0.84, 0.040, "gold"),
        (2.80, 0.90, 0.043, "red"),
        (4.20, 0.94, 0.036, "gold"),
    ]
    for index, (angle, height, radius, kind) in enumerate(bauble_specs):
        taper = 1.0 - (height - 0.26) / 1.12 * 0.62
        distance = 0.44 * taper + 0.02
        position = (
            base_x + math.cos(angle) * distance,
            base_y + math.sin(angle) * distance,
            height,
        )
        material = materials["bauble_red"] if kind == "red" else materials["bauble_gold"]
        geom.ellipsoid(f"tree bauble {index}", position, (radius, radius, radius), material, 24, 12)
        geom.ellipsoid(
            f"tree bauble cap {index}",
            (position[0], position[1], position[2] + radius * 0.92),
            (radius * 0.26, radius * 0.26, radius * 0.22),
            materials["gold"],
            12,
            6,
        )
        geom.poly_tube(
            f"tree bauble thread {index}",
            [position, (position[0], position[1], position[2] + radius + 0.06)],
            0.0022,
            materials["wire"],
            bevel_resolution=1,
        )
    return created


def build_lamp(materials: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    """A desk lamp about 1.2 units tall whose shade throws the warm key."""
    created: dict[str, bpy.types.Object] = {}
    x, y = config.LAMP_POS
    geom.cylinder("lamp base", (x, y, 0.026), 0.185, 0.052, materials["brass"], 32)
    geom.cylinder("lamp base collar", (x, y, 0.066), 0.068, 0.036, materials["brass"], 20)

    stem_points = [
        (x, y, 0.070),
        (x, y, 0.42),
        (x - 0.020, y - 0.014, 0.70),
        (x + 0.060, y - 0.042, 0.90),
    ]
    geom.poly_tube("lamp stem", stem_points, 0.020, materials["brass"], bevel_resolution=4)

    shade_center = (x + 0.075, y - 0.055, 0.905)
    shade = geom.MeshBuilder()
    geom.lathe(
        shade,
        [(0.265, 0.0), (0.120, 0.255), (0.104, 0.255), (0.248, 0.0)],
        segments=40,
    )
    shade_obj = shade.build(
        "lamp shade", [materials["shade_outer"], materials["shade_inner"]], smooth=True
    )
    shade_obj.location = shade_center
    shade_obj.rotation_euler = (0.66, 0.0, 0.0)
    solidify = shade_obj.modifiers.new("shade thickness", "SOLIDIFY")
    solidify.thickness = 0.011
    solidify.offset = 0.0
    solidify.material_offset = 1
    solidify.material_offset_rim = 1
    created["shade"] = shade_obj

    # The bulb sits at the shade mouth so the warm disc is actually seen.
    bulb_position = (
        shade_center[0] - 0.035,
        shade_center[1] - 0.045,
        shade_center[2] - 0.055,
    )
    geom.ellipsoid("lamp bulb", bulb_position, (0.052, 0.052, 0.060), materials["bulb"], 18, 10)
    created["bulb_position"] = bulb_position
    return created


def build_mug(materials: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    """A thick ceramic mug with a real wall and a handle."""
    created: dict[str, bpy.types.Object] = {}
    x, y = config.MUG_POS
    scale = 1.42
    profile = [
        (0.0, 0.0),
        (0.084, 0.0),
        (0.092, 0.020),
        (0.098, 0.132),
        (0.096, 0.160),
        (0.082, 0.162),
        (0.080, 0.134),
        (0.074, 0.026),
        (0.0, 0.022),
    ]
    profile = [(radius * scale, height * scale) for radius, height in profile]
    builder = geom.MeshBuilder()
    geom.lathe(builder, profile, segments=48, center=(x, y, 0.0))
    mug = builder.build("ceramic mug", [materials["ceramic"]], smooth=True)
    created["mug"] = mug

    handle = geom.torus(
        "mug handle",
        (x + 0.100 * scale, y, 0.086 * scale),
        0.052 * scale,
        0.014 * scale,
        materials["ceramic"],
        (math.pi / 2.0, 0.0, 0.0),
        major_segments=32,
        minor_segments=12,
    )
    created["handle"] = handle

    geom.cylinder("mug coffee", (x, y, 0.126 * scale), 0.079 * scale, 0.004, materials["coffee"], 40)
    return created


def build_background(materials: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    """The layered winter night seen through the window."""
    created: dict[str, bpy.types.Object] = {}

    dome = geom.ellipsoid(
        "night sky dome",
        (0.0, 6.0, 0.0),
        (60.0, 60.0, 60.0),
        materials["sky"],
        48,
        24,
    )
    created["dome"] = dome

    # Snow field.
    geom.box(
        "snow field",
        (0.0, 14.0, -0.30),
        (70.0, 30.0, 0.30),
        materials["snow_field"],
    )

    # Two mountain ridges built from individual peaks, each wearing a snow
    # cap that follows the slope instead of a degenerate overlapping strip.
    ridges = [
        (19.0, 8.5, 1.95, 17, materials["rock_far"], 0.72),
        (13.2, 6.0, 1.15, 13, materials["rock_near"], 0.60),
    ]
    for ridge_index, (distance, span, peak_height, count, rock, snow_line) in enumerate(ridges):
        rng = random.Random(900 + ridge_index)
        builder = geom.MeshBuilder()
        caps = geom.MeshBuilder()
        base = -3.0
        step = 2.0 * span / count
        for index in range(count):
            x = -span + step * (index + 0.5) + rng.uniform(-step * 0.18, step * 0.18)
            height = peak_height * rng.uniform(0.42, 1.0)
            half_width = step * rng.uniform(0.62, 1.05)
            depth = distance + rng.uniform(-0.6, 0.6)
            builder.add(
                [
                    (x - half_width, depth, base),
                    (x + half_width, depth, base),
                    (x, depth, height),
                ],
                [(0, 1, 2)],
                0,
            )
            # The snow cap is the same triangle trimmed at the snow line.
            cap_base = base + (snow_line - base) * rng.uniform(0.40, 0.68)
            if cap_base < height - 0.02:
                shrink = (height - cap_base) / (height - base)
                cap_width = half_width * shrink
                caps.add(
                    [
                        (x - cap_width, depth - 0.02, cap_base),
                        (x + cap_width, depth - 0.02, cap_base),
                        (x, depth - 0.02, height),
                    ],
                    [(0, 1, 2)],
                    0,
                )
        builder.build(f"mountain ridge {ridge_index}", [rock], smooth=False)
        caps.build(f"mountain snow {ridge_index}", [materials["snow_cap"]], smooth=False)

    # A small lit village on the snow field, spread wide so the window
    # never reads as one blocked centre.
    village = geom.MeshBuilder()
    windows = geom.MeshBuilder()
    rng = random.Random(2024)
    for index in range(16):
        x = rng.uniform(-4.6, 4.6)
        depth = rng.uniform(8.4, 10.8)
        width = rng.uniform(0.20, 0.34)
        depth_size = rng.uniform(0.18, 0.26)
        wall_height = rng.uniform(0.18, 0.30)
        base_z = -0.15
        village.add(
            [
                (x - width / 2, depth - depth_size / 2, base_z),
                (x + width / 2, depth - depth_size / 2, base_z),
                (x + width / 2, depth + depth_size / 2, base_z),
                (x - width / 2, depth + depth_size / 2, base_z),
                (x - width / 2, depth - depth_size / 2, base_z + wall_height),
                (x + width / 2, depth - depth_size / 2, base_z + wall_height),
                (x + width / 2, depth + depth_size / 2, base_z + wall_height),
                (x - width / 2, depth + depth_size / 2, base_z + wall_height),
                (x, depth - depth_size / 2, base_z + wall_height + width * 0.55),
                (x, depth + depth_size / 2, base_z + wall_height + width * 0.55),
            ],
            [
                (0, 1, 2, 3), (4, 5, 6, 7),
                (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
                (4, 8, 9, 6, 5),
            ],
            0,
        )
        for _ in range(rng.randint(2, 3)):
            window_x = x + rng.uniform(-width * 0.28, width * 0.28)
            window_z = base_z + wall_height * rng.uniform(0.30, 0.70)
            size = rng.uniform(0.050, 0.078)
            windows.add(
                [
                    (window_x - size / 2, depth - depth_size / 2 - 0.012, window_z - size / 2),
                    (window_x + size / 2, depth - depth_size / 2 - 0.012, window_z - size / 2),
                    (window_x + size / 2, depth - depth_size / 2 - 0.012, window_z + size / 2),
                    (window_x - size / 2, depth - depth_size / 2 - 0.012, window_z + size / 2),
                ],
                [(0, 1, 2, 3)],
                0,
            )
    created["village"] = village.build("village houses", [materials["house"]], smooth=False)
    village_windows = windows.build("village windows", [materials["village_window"]], smooth=False)
    created["village_windows"] = village_windows

    # A few dark pines in the middle distance to break up the snow field.
    pines = geom.MeshBuilder()
    for index in range(13):
        rng_x = rng.uniform(-5.0, 5.0)
        depth = rng.uniform(5.8, 7.8)
        height = rng.uniform(0.30, 0.52)
        base_z = -0.15
        radius = height * 0.34
        pines.add(
            [
                (rng_x - radius, depth, base_z),
                (rng_x + radius, depth, base_z),
                (rng_x, depth, base_z + height),
            ],
            [(0, 1, 2)],
            0,
        )
    created["pines"] = pines.build("distant pines", [materials["pine"]], smooth=False)

    # The moon: a small glowing disc sitting inside the visible sky.
    moon_position = (-2.61, 8.5, 2.30)
    moon = geom.ellipsoid(
        "moon",
        moon_position,
        (0.17, 0.17, 0.17),
        materials["moon"],
        32,
        16,
    )
    created["moon"] = moon
    return created


def _glowing_shade() -> bpy.types.Material:
    """The lamp shade glows warm on the outside as well as the inside.

    A desk lamp left on at night reads as a warm paper shade, not a dark
    cone, so the outside carries a soft emission of its own.
    """
    material = mats.principled("lamp shade outside", (0.72, 0.56, 0.34), 0.45)
    shader = material.node_tree.nodes["Principled BSDF"]
    mats.set_input(shader, "Emission Color", (1.0, 0.58, 0.24, 1.0))
    mats.set_input(shader, "Emission Strength", 1.8)
    return material


def set_materials() -> dict[str, bpy.types.Material]:
    """Materials for the diorama."""
    bulb, bulb_strength = mats.emission_material("tree bulb", (1.0, 0.46, 0.09), 4.0)
    village_window, _ = mats.emission_material("village window", (1.0, 0.60, 0.22), 14.0)
    moon, _ = mats.emission_material("moon", (0.96, 0.94, 0.84), 4.0)
    moon_shadow, _ = mats.emission_material("moon shadow", (0.0, 0.0, 0.0), 0.0)
    shade_inner, shade_inner_strength = mats.emission_material(
        "lamp shade interior", (1.0, 0.60, 0.24), 9.5
    )
    star, star_strength = mats.emission_material("gold star", (1.0, 0.76, 0.30), 5.0)
    rainbow, rainbow_strength = mats.rainbow_material("rainbow ball")
    return {
        "wood": mats.wood_material("warm walnut sill"),
        "wood_dark": mats.principled("dark stained wood", (0.055, 0.030, 0.016), 0.42),
        "wall": mats.principled("deep warm wall", (0.075, 0.062, 0.056), 0.85),
        "frame": mats.principled("painted window frame", (0.30, 0.22, 0.145), 0.44),
        "glass": mats.glass_haze_material("window glass sheen"),
        "snow": mats.snow_material("fresh snow"),
        "snow_field": mats.snow_material("distant snow field", (0.30, 0.38, 0.58)),
        "rock": mats.principled("mountain rock", (0.055, 0.075, 0.155), 0.82),
        "rock_far": mats.mountain_material(
            "far mountain", (0.048, 0.062, 0.125), (0.105, 0.135, 0.215), (-3.0, 2.0)
        ),
        "rock_near": mats.mountain_material(
            "near mountain", (0.030, 0.042, 0.098), (0.068, 0.092, 0.165), (-3.0, 1.2)
        ),
        "snow_cap": mats.mountain_material(
            "mountain snow", (0.40, 0.50, 0.68), (0.54, 0.64, 0.82), (-3.0, 2.0)
        ),
        "house": mats.principled("village house", (0.030, 0.040, 0.085), 0.75),
        "pine": mats.principled("distant pine", (0.020, 0.038, 0.055), 0.80),
        "sky": mats.night_sky_material("winter night sky"),
        "needle_dark": mats.needle_material("dark fir needles", (0.022, 0.062, 0.038)),
        "needle_core": mats.principled("tree core shadow", (0.008, 0.024, 0.014), 0.85),
        "needle_mid": mats.needle_material("fir needles", (0.040, 0.108, 0.062)),
        "needle_light": mats.needle_material("fir needle tips", (0.078, 0.165, 0.090)),
        "needle_blue": mats.needle_material("moonlit needle tips", (0.100, 0.180, 0.162)),
        "bark": mats.principled("tree bark", (0.065, 0.040, 0.028), 0.85),
        "brass": mats.gold_material("brass lamp", (0.72, 0.52, 0.24)),
        "gold": mats.gold_material("gold bauble cap", (0.88, 0.68, 0.30)),
        "bauble_red": mats.principled("red bauble", (0.52, 0.045, 0.055), 0.09),
        "bauble_gold": mats.gold_material("gold bauble", (0.92, 0.72, 0.30), 0.09),
        "wire": mats.principled("light wire", (0.05, 0.04, 0.035), 0.6),
        "bulb": bulb,
        "bulb_strength": bulb_strength,
        "village_window": village_window,
        "moon": moon,
        "moon_shadow": moon_shadow,
        "shade_outer": _glowing_shade(),
        "shade_inner": shade_inner,
        "shade_inner_strength": shade_inner_strength,
        "star": star,
        "star_strength": star_strength,
        "ceramic": mats.ceramic_material("cream ceramic"),
        "coffee": mats.principled("coffee", (0.045, 0.022, 0.012), 0.10),
        "rainbow": rainbow,
        "rainbow_strength": rainbow_strength,
    }
