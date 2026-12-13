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

    # The window is a dark solid timber frame with a real stepped moulding.
    # A flat painted rectangle was one of the things that read as cardboard.
    frame = materials["frame_wood"]
    for side in (-1, 1):
        x = side * (half + 0.09)
        geom.box(
            f"window jamb {side}",
            (x, wall_y - 0.11, top / 2.0),
            (0.18, 0.26, top + 0.2),
            frame,
            bevel=0.014,
        )
        # The bead: a narrower lip standing proud of the jamb.
        geom.box(
            f"window jamb bead {side}",
            (side * (half + 0.012), wall_y - 0.22, top / 2.0),
            (0.055, 0.075, top + 0.2),
            frame,
            bevel=0.010,
        )
    geom.box(
        "window head rail",
        (0.0, wall_y - 0.11, top + 0.10),
        (2 * half + 0.36, 0.26, 0.20),
        frame,
        bevel=0.014,
    )
    geom.box(
        "window head bead",
        (0.0, wall_y - 0.22, top + 0.022),
        (2 * half + 0.36, 0.075, 0.055),
        frame,
        bevel=0.010,
    )
    geom.box(
        "window sill board",
        (0.0, wall_y - 0.15, 0.015),
        (2 * half + 0.40, 0.34, 0.05),
        frame,
        bevel=0.008,
    )

    # No glass pane: a reflective sheet multiplied the window frame and the
    # tree into doubled silhouettes.

    # A single continuous dusting along the back of the board. The separate
    # white clumps of the first version read as torn paper.
    snow = geom.grid_snow(
        "snow on the sill",
        (0.0, back - 0.12, 0.008),
        (8.0, 0.26, 0.02),
        materials["snow"],
        subdivisions=90,
        amplitude=0.006,
    )
    created["snow"] = snow
    return created


def build_tree(materials: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    """A layered fir with real needles, a gold star, fairy lights and baubles."""
    created: dict[str, bpy.types.Object] = {}
    rng = random.Random(4711)
    base_x, base_y = config.TREE_POS

    geom.cylinder("tree stand", (base_x, base_y, 0.028), 0.155, 0.056, materials["wood_dark"], 24)
    geom.cylinder("tree trunk", (base_x, base_y, 0.24), 0.038, 0.44, materials["bark"], 16)

    tiers = [
        (0.34, 0.450, 0.26),
        (0.54, 0.380, 0.26),
        (0.74, 0.310, 0.25),
        (0.95, 0.240, 0.24),
        (1.15, 0.160, 0.22),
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

    # The leader is a cluster of needles rather than a smooth cone, so the
    # top of the tree matches the rest of it. It has to be added before the
    # foliage is built, or the strands are silently dropped.
    for sprig_index in range(9):
        angle = math.tau * sprig_index / 9
        direction = Vector((math.cos(angle) * 0.35, math.sin(angle) * 0.35, 1.0)).normalized()
        origin = (
            base_x + math.cos(angle) * 0.035,
            base_y + math.sin(angle) * 0.035,
            1.32,
        )
        _sprig(foliage, origin, tuple(direction), 0.24, rng, (1, 2, 3), 0.030)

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

    # The star is a solid brass five point star with a real thickness and a
    # fixing rod that runs down into the leader, so it is mounted rather
    # than floating above the tree.
    star_builder = geom.MeshBuilder()
    geom.star(star_builder, (base_x, base_y, 1.58), 0.110, 0.046, 5, 0.058)
    star = star_builder.build("tree star", [materials["star_metal"]], smooth=False)
    created["star"] = star
    geom.cylinder(
        "star fixing rod",
        (base_x, base_y, 1.475),
        0.009,
        0.20,
        materials["brass"],
        10,
    )
    created["star"] = star

    # Fairy lights: a spiral of warm bulbs with a thin wire.
    bulbs = geom.MeshBuilder()
    wire_points = []
    bulb_count = 26
    previous = None
    for index in range(bulb_count):
        t = index / (bulb_count - 1)
        angle = t * math.tau * 3.1
        height = 0.30 + t * 1.06
        radius = 0.42 * (1.0 - (height - 0.30) / 1.06 * 0.66)
        point = (base_x + math.cos(angle) * radius, base_y + math.sin(angle) * radius, height)
        if previous is not None:
            # The wire sags between the bulbs instead of running dead
            # straight, which is what stops the lights looking like
            # stickers floating on the branches.
            midpoint = tuple(
                (previous[i] + point[i]) / 2.0 - 0.022 for i in range(3)
            )
            wire_points.append(midpoint)
        wire_points.append(point)
        previous = point
        geom.ellipsoid(
            f"tree bulb {index}",
            point,
            (0.016, 0.016, 0.016),
            materials["bulb"],
            12,
            6,
        )
    geom.poly_tube("tree light wire", wire_points, 0.0055, materials["wire"], bevel_resolution=2)
    created["bulbs"] = bulbs

    # Baubles in red and gold. Each one hangs from the wire itself, so
    # nothing floats free of the tree.
    bauble_specs = [
        (0.40, 0.40, 0.048, "red"),
        (2.10, 0.66, 0.042, "gold"),
        (3.60, 0.54, 0.045, "red"),
        (4.80, 0.82, 0.038, "gold"),
        (5.90, 0.62, 0.046, "red"),
        (0.90, 0.88, 0.040, "gold"),
        (2.80, 0.94, 0.043, "red"),
        (4.20, 0.98, 0.036, "gold"),
    ]
    for index, (angle, height, radius, kind) in enumerate(bauble_specs):
        taper = 1.0 - (height - 0.30) / 1.06 * 0.66
        distance = 0.42 * taper + 0.015
        anchor = (
            base_x + math.cos(angle) * distance,
            base_y + math.sin(angle) * distance,
            height,
        )
        # The bauble hangs below its anchor on a short thread.
        position = (anchor[0], anchor[1], anchor[2] - radius - 0.055)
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
            [position, anchor],
            0.0026,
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

    # The arm curves up and over so it meets the top of the shade. A stem
    # that simply stops in mid air was one of the things that gave the
    # lamp away.
    shade_center = (x + 0.075, y - 0.055, 0.905)
    shade_tilt = 0.66
    apex = (
        shade_center[0],
        shade_center[1] - 0.255 * math.sin(shade_tilt),
        shade_center[2] + 0.255 * math.cos(shade_tilt),
    )
    stem_points = [
        (x, y, 0.070),
        (x, y, 0.42),
        (x - 0.010, y - 0.060, 0.76),
        (x + 0.030, y - 0.140, 0.98),
        (apex[0], apex[1], apex[2] - 0.015),
    ]
    geom.poly_tube("lamp stem", stem_points, 0.020, materials["brass"], bevel_resolution=4)
    # The collar that hides the joint where the arm meets the shade.
    geom.ellipsoid(
        "lamp shade collar",
        (apex[0], apex[1], apex[2] - 0.020),
        (0.040, 0.040, 0.046),
        materials["brass"],
        20,
        12,
    )

    # The shade is a closed shell: the outside in painted brass linen and
    # the inside in a warm emitter. Leaving the small end open put a dark
    # hole in the top of the lamp.
    shade = geom.MeshBuilder()
    geom.lathe(
        shade,
        [(0.265, 0.0), (0.120, 0.255), (0.0, 0.272)],
        segments=48,
        mat_index=0,
    )
    geom.lathe(
        shade,
        [(0.0, 0.258), (0.104, 0.243), (0.248, 0.0)],
        segments=48,
        mat_index=1,
    )
    shade_obj = shade.build(
        "lamp shade", [materials["shade_outer"], materials["shade_inner"]], smooth=True
    )
    shade_obj.location = shade_center
    shade_obj.rotation_euler = (shade_tilt, 0.0, 0.0)
    created["shade"] = shade_obj

    # The bulb sits just inside the shade mouth. It is kept dim and warm:
    # a bright white sphere read as a floating dot rather than a lamp.
    bulb_position = (
        shade_center[0] - 0.020,
        shade_center[1] - 0.020,
        shade_center[2] - 0.030,
    )
    geom.ellipsoid("lamp bulb", bulb_position, (0.040, 0.040, 0.046), materials["lamp_bulb"], 18, 10)
    created["bulb_position"] = bulb_position
    return created


def build_mug(materials: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    """A thick glazed mug on a braided coaster."""
    created: dict[str, bpy.types.Object] = {}
    x, y = config.MUG_POS
    scale = 1.42

    # A braided coaster under the mug, so it is not standing on bare wood.
    geom.cylinder(
        "woven coaster",
        (x, y, 0.006),
        0.165 * scale,
        0.012,
        materials["coaster"],
        48,
    )

    profile = [
        (0.0, 0.0),
        (0.084, 0.0),
        (0.092, 0.020),
        (0.098, 0.132),
        (0.098, 0.150),
    ]
    # The rim rolls over in a rounded lip rather than ending in a hard edge.
    for step in range(4):
        angle = math.pi * step / 3.0
        profile.append((0.090 + 0.008 * math.cos(angle), 0.150 + 0.008 * math.sin(angle)))
    profile += [
        (0.080, 0.134),
        (0.074, 0.026),
        (0.0, 0.022),
    ]
    profile = [(radius * scale, height * scale) for radius, height in profile]
    builder = geom.MeshBuilder()
    geom.lathe(builder, profile, segments=128, center=(x, y, 0.012))
    mug = builder.build("ceramic mug", [materials["ceramic"]], smooth=True)
    created["mug"] = mug

    handle = geom.torus(
        "mug handle",
        (x + 0.100 * scale, y, 0.086 * scale),
        0.052 * scale,
        0.014 * scale,
        materials["ceramic"],
        (math.pi / 2.0, 0.0, 0.0),
        major_segments=48,
        minor_segments=16,
    )
    created["handle"] = handle

    geom.cylinder(
        "mug coffee",
        (x, y, 0.012 + 0.126 * scale),
        0.079 * scale,
        0.004,
        materials["coffee"],
        64,
    )
    return created


def _add_cone(
    builder: geom.MeshBuilder,
    x: float,
    y: float,
    base_z: float,
    radius: float,
    height: float,
    sides: int = 8,
    mat_index: int = 0,
) -> None:
    """A single foliage cone with a rounded, slightly leaning tip."""
    verts = []
    for index in range(sides):
        angle = geom.TAU * index / sides
        verts.append((x + radius * math.cos(angle), y + radius * math.sin(angle), base_z))
    verts.append((x + radius * 0.10, y - radius * 0.16, base_z + height))
    faces = [(index, (index + 1) % sides, sides) for index in range(sides)]
    faces.append(tuple(range(sides)))
    builder.add(verts, faces, mat_index)


def _add_fir(
    builder: geom.MeshBuilder,
    x: float,
    y: float,
    base_z: float,
    height: float,
    radius: float,
    rng: random.Random,
    mat_index: int = 0,
) -> None:
    """A fir built from stacked foliage skirts, never a flat triangle."""
    tiers = 4
    for tier in range(tiers):
        t = tier / (tiers - 1)
        tier_base = base_z + height * (0.10 + 0.58 * t)
        tier_height = height * (0.46 - 0.09 * t)
        tier_radius = radius * (1.0 - 0.70 * t)
        _add_cone(
            builder,
            x + rng.uniform(-0.04, 0.04),
            y + rng.uniform(-0.04, 0.04),
            tier_base,
            tier_radius,
            tier_height,
            8,
            mat_index,
        )


def build_background(materials: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    """The winter night seen through the window.

    Everything in here is modelled to be defocused. At a macro aperture
    the window collapses into a field of soft warm discs, so the scene is
    built as volumetric firs at three depths plus a scatter of small
    emissive points whose sizes vary, which is what produces bokeh discs
    of clearly different diameters.
    """
    created: dict[str, bpy.types.Object] = {}

    # The night itself: a dark dome with a clean gradient. The top of the
    # frame stays almost black so overlaid text has somewhere to sit.
    dome = geom.ellipsoid(
        "night sky dome",
        (0.0, 6.0, 0.0),
        (60.0, 60.0, 60.0),
        materials["sky"],
        48,
        24,
    )
    created["dome"] = dome

    # Snow field: gently undulating, cold and dark rather than white.
    ground = geom.grid_snow(
        "snow field",
        (0.0, 40.0, -0.30),
        (64.0, 82.0, 0.02),
        materials["snow_field"],
        subdivisions=48,
        amplitude=0.07,
        phase=1.3,
    )
    created["ground"] = ground

    # Three bands of firs at increasing distance and size. The heights are
    # chosen so the tree tops land in the middle band of the window: they
    # read as dark silhouettes against the moonlit snow, and they stay
    # clear of the area reserved for overlaid text.
    rng = random.Random(1207)
    firs = geom.MeshBuilder()
    bands = [
        (5.8, 7, 0.45, 0.85),
        (10.0, 9, 0.65, 1.15),
        (15.4, 12, 0.90, 1.50),
    ]
    for band_index, (depth, count, min_h, max_h) in enumerate(bands):
        for _ in range(count):
            x = rng.uniform(-7.5, 7.5)
            y = depth + rng.uniform(-1.8, 1.8)
            base = -0.24 + rng.uniform(-0.06, 0.06)
            height = rng.uniform(min_h, max_h)
            radius = height * rng.uniform(0.19, 0.28)
            _add_fir(firs, x, y, base, height, radius, rng, band_index)
    created["firs"] = firs.build(
        "distant firs",
        [materials["fir_near"], materials["fir_mid"], materials["fir_far"]],
        smooth=True,
    )

    # The scatter of light that becomes the bokeh. The points are grouped
    # into small clusters rather than spread evenly, because an even
    # spread over the whole window reads as a painted backdrop rather
    # than as a village seen through glass.
    lights = geom.MeshBuilder()
    rng = random.Random(3311)
    index = 0
    for cluster in range(16):
        cluster_x = rng.uniform(-5.2, 5.2)
        cluster_y = rng.uniform(3.6, 22.0)
        cluster_z = rng.uniform(-0.30, 2.40)
        members = rng.randint(4, 9)
        for _ in range(members):
            x = cluster_x + rng.gauss(0.0, 0.34)
            y = cluster_y + rng.gauss(0.0, 0.70)
            z = cluster_z + rng.gauss(0.0, 0.22)
            # Larger, dimmer sources read as softer discs than small
            # bright ones, which look like painted dots.
            size = rng.uniform(0.026, 0.072) * (1.0 + (y - 3.6) * 0.022)
            cool = rng.random() < 0.14
            geom.ellipsoid(
                f"bokeh point {index}",
                (x, y, z),
                (size, size, size),
                materials["bokeh_cool"] if cool else materials["bokeh_warm"],
                10,
                6,
            )
            index += 1
    created["bokeh"] = lights

    return created
def _glowing_shade() -> bpy.types.Material:
    """The lamp shade glows warm on the outside as well as the inside.

    A desk lamp left on at night reads as a warm paper shade, not a dark
    cone, so the outside carries a soft emission of its own. The emission
    fades towards the mouth so the shade has a gradient instead of a flat
    white patch.
    """
    material = mats.principled("lamp shade outside", (0.62, 0.47, 0.30), 0.52)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]
    coord = tree.nodes.new("ShaderNodeTexCoord")
    separate = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(coord.outputs["Object"], separate.inputs["Vector"])
    remap = tree.nodes.new("ShaderNodeMapRange")
    remap.inputs["From Min"].default_value = -0.14
    remap.inputs["From Max"].default_value = 0.14
    remap.inputs["To Min"].default_value = 0.22
    remap.inputs["To Max"].default_value = 0.72
    tree.links.new(separate.outputs["Z"], remap.inputs["Value"])
    tree.links.new(remap.outputs["Result"], shader.inputs["Emission Strength"])
    mats.set_input(shader, "Emission Color", (1.0, 0.52, 0.19, 1.0))
    return material


def _star_metal() -> bpy.types.Material:
    """Brushed brass with a warm inner glow, so the star reads as a star
    rather than as a white slash where the rim light catches it."""
    material = mats.gold_material("brushed brass star", (0.80, 0.62, 0.32), 0.48)
    shader = material.node_tree.nodes["Principled BSDF"]
    mats.set_input(shader, "Emission Color", (1.0, 0.74, 0.34, 1.0))
    mats.set_input(shader, "Emission Strength", 0.85)
    return material


def set_materials() -> dict[str, bpy.types.Material]:
    """Materials for the diorama."""
    bulb, bulb_strength = mats.emission_material("tree bulb", (1.0, 0.46, 0.09), 4.0)
    shade_inner, shade_inner_strength = mats.emission_material(
        "lamp shade interior", (1.0, 0.58, 0.22), 18.0
    )
    lamp_bulb, _ = mats.emission_material("lamp bulb glass", (1.0, 0.62, 0.30), 3.2)
    bokeh_warm, _ = mats.emission_material("bokeh warm lamp", (1.0, 0.54, 0.17), 6.5)
    bokeh_cool, _ = mats.emission_material("bokeh cool point", (0.72, 0.86, 1.0), 7.0)
    rainbow, rainbow_strength = mats.rainbow_felt_material(
        "rainbow felt ball", config.BALL_CENTER
    )
    return {
        "wood": mats.wood_material("warm walnut sill"),
        "wood_dark": mats.principled("dark stained wood", (0.055, 0.030, 0.016), 0.42),
        "frame_wood": mats.wood_material("dark solid window frame"),
        "wall": mats.principled("deep warm wall", (0.075, 0.062, 0.056), 0.85),
        "glass": mats.glass_haze_material("window glass sheen"),
        "snow": mats.snow_material("fresh snow"),
        "snow_field": mats.snow_material("distant snow field", (0.400, 0.500, 0.690)),
        "sky": mats.night_sky_material("winter night sky"),
        "fir_near": mats.fir_material("near fir", (0.016, 0.026, 0.038)),
        "fir_mid": mats.fir_material("mid fir", (0.026, 0.040, 0.058)),
        "fir_far": mats.fir_material("far fir", (0.040, 0.058, 0.085)),
        "bokeh_warm": bokeh_warm,
        "bokeh_cool": bokeh_cool,
        "needle_dark": mats.needle_material("dark fir needles", (0.022, 0.062, 0.038)),
        "needle_core": mats.principled("tree core shadow", (0.008, 0.024, 0.014), 0.85),
        "needle_mid": mats.needle_material("fir needles", (0.040, 0.108, 0.062)),
        "needle_light": mats.needle_material("fir needle tips", (0.078, 0.165, 0.090)),
        "needle_blue": mats.needle_material("moonlit needle tips", (0.100, 0.180, 0.162)),
        "bark": mats.principled("tree bark", (0.065, 0.040, 0.028), 0.85),
        "brass": mats.gold_material("brass lamp", (0.72, 0.52, 0.24)),
        "gold": mats.gold_material("gold bauble cap", (0.88, 0.68, 0.30)),
        "star_metal": _star_metal(),
        "bauble_red": mats.principled("red bauble", (0.52, 0.045, 0.055), 0.09),
        "bauble_gold": mats.gold_material("gold bauble", (0.92, 0.72, 0.30), 0.09),
        "wire": mats.principled("light wire", (0.05, 0.04, 0.035), 0.6),
        "bulb": bulb,
        "lamp_bulb": lamp_bulb,
        "bulb_strength": bulb_strength,
        "shade_outer": _glowing_shade(),
        "shade_inner": shade_inner,
        "shade_inner_strength": shade_inner_strength,
        "ceramic": mats.speckled_glaze_material("cream glazed ceramic"),
        "coaster": mats.woven_material("braided coaster"),
        "coffee": mats.principled("coffee", (0.045, 0.022, 0.012), 0.10),
        "rainbow": rainbow,
        "rainbow_strength": rainbow_strength,
        "rainbow_fuzz": mats.rainbow_hair_material("rainbow felt fuzz", config.BALL_CENTER),
    }
