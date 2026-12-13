"""The little room from the user's video.

A pale, bright box: a cross paned window in the back wall, a shelf of
miniature books and a stack of bedding on the left, a glass wind chime
and a plant on the right. Everything is real geometry so the room holds
up under a close lens.
"""

from __future__ import annotations

import math
import random
from typing import Sequence

import bpy
from mathutils import Vector

from . import config, geom, mats

Vec3 = tuple[float, float, float]

WALL = "room wall"
FLOOR = "room floor"
CREAM = "cream white"


def _rounded_box(
    name: str,
    center: Vec3,
    size: Vec3,
    material: bpy.types.Material,
    bevel: float = 0.02,
) -> bpy.types.Object:
    return geom.box(name, center, size, material, bevel=bevel, segments=3)


def build_room(materials: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    """The little room, restored from the user's frames.

    A four pane window onto a blue sky with green leaves, a shelf of
    miniature books and a wicker basket with stacked bedding on the left,
    a glass wind chime and a small side table on the right, and the toys
    on the floor. Every object is named so it can be managed as a set
    later.
    """
    created: dict[str, bpy.types.Object] = {}
    half = config.ROOM_HALF_WIDTH
    back = config.ROOM_BACK_Y
    front = config.ROOM_FRONT_Y
    height = config.ROOM_HEIGHT
    depth = back - front

    # --- shell -----------------------------------------------------------
    created["floor"] = _rounded_box(
        "room_floor",
        (0.0, (front + back) / 2.0, -0.06),
        (2 * half + 0.2, depth + 0.2, 0.12),
        materials[FLOOR],
        0.03,
    )
    created["ceiling"] = _rounded_box(
        "room_ceiling",
        (0.0, (front + back) / 2.0, height),
        (2 * half + 0.2, depth + 0.2, 0.10),
        materials[WALL],
        0.02,
    )
    created["wall_left"] = _rounded_box(
        "room_wall_left",
        (-half - 0.06, (front + back) / 2.0, height / 2.0),
        (0.12, depth + 0.2, height),
        materials[WALL],
        0.02,
    )
    created["wall_right"] = _rounded_box(
        "room_wall_right",
        (half + 0.06, (front + back) / 2.0, height / 2.0),
        (0.12, depth + 0.2, height),
        materials[WALL],
        0.02,
    )

    # --- the four pane window --------------------------------------------
    win_half = 0.60
    win_bottom = 1.00
    win_top = 1.98
    geom.box(
        "wall_back_below_window",
        (0.0, back + 0.06, (win_bottom - 0.1) / 2.0),
        (2 * half, 0.12, win_bottom + 0.1),
        materials[WALL],
        bevel=0.02,
    )
    geom.box(
        "wall_back_above_window",
        (0.0, back + 0.06, (win_top + height) / 2.0),
        (2 * half, 0.12, height - win_top),
        materials[WALL],
        bevel=0.02,
    )
    for side in (-1, 1):
        geom.box(
            f"wall_back_beside_window_{side}",
            (side * (win_half + (half - win_half) / 2.0), back + 0.06, (win_bottom + win_top) / 2.0),
            (half - win_half, 0.12, win_top - win_bottom),
            materials[WALL],
            bevel=0.02,
        )
    geom.box(
        "window_frame_left",
        (-win_half - 0.050, back + 0.02, (win_bottom + win_top) / 2.0),
        (0.10, 0.17, win_top - win_bottom + 0.20),
        materials[CREAM],
        bevel=0.012,
    )
    geom.box(
        "window_frame_right",
        (win_half + 0.050, back + 0.02, (win_bottom + win_top) / 2.0),
        (0.10, 0.17, win_top - win_bottom + 0.20),
        materials[CREAM],
        bevel=0.012,
    )
    geom.box(
        "window_frame_head",
        (0.0, back + 0.02, win_top + 0.050),
        (2 * win_half + 0.20, 0.17, 0.10),
        materials[CREAM],
        bevel=0.012,
    )
    geom.box(
        "window_frame_sill",
        (0.0, back + 0.02, win_bottom - 0.050),
        (2 * win_half + 0.20, 0.17, 0.10),
        materials[CREAM],
        bevel=0.012,
    )
    geom.box(
        "window_mullion_vertical",
        (0.0, back + 0.02, (win_bottom + win_top) / 2.0),
        (0.036, 0.12, win_top - win_bottom),
        materials[CREAM],
        bevel=0.008,
    )
    geom.box(
        "window_mullion_horizontal",
        (0.0, back + 0.02, (win_bottom + win_top) / 2.0),
        (2 * win_half, 0.12, 0.036),
        materials[CREAM],
        bevel=0.008,
    )

    # --- outside: blue sky and green leaves --------------------------------
    created["sky_backdrop"] = geom.mesh_object(
        "outside_sky",
        [
            (-8.0, back + 3.4, -2.5),
            (8.0, back + 3.4, -2.5),
            (8.0, back + 3.4, 5.0),
            (-8.0, back + 3.4, 5.0),
        ],
        [(0, 1, 2, 3)],
        materials["sky_outside"],
        False,
    )
    rng = random.Random(313)
    canopy = geom.MeshBuilder()
    for index in range(48):
        x = rng.uniform(-3.4, 3.4)
        z = rng.uniform(1.20, 3.00)
        y = back + rng.uniform(2.40, 3.10)
        size = rng.uniform(0.11, 0.24)
        geom.ellipsoid(
            f"leaf_cluster_{index}",
            (x, y, z),
            (size, size * 0.55, size * 0.80),
            materials["leaf_mass"],
            12,
            8,
        )
    created["leaves"] = canopy.build("outside_leaves", [materials["leaf_mass"]], smooth=True)

    trunk = geom.MeshBuilder()
    for index in range(4):
        x = -1.6 + index * 1.05
        geom.spindle(
            trunk,
            (x, back + 3.0, 0.9),
            (x + rng.uniform(-0.3, 0.3), back + 2.85, rng.uniform(2.0, 2.9)),
            rng.uniform(0.035, 0.060),
            sides=5,
        )
    created["tree_trunks"] = trunk.build("outside_tree_trunks", [materials["trunk"]], smooth=True)

    # --- left of the room --------------------------------------------------
    shelf_z = 1.44
    geom.box(
        "bookshelf_board",
        (-half + 0.11, 0.88, shelf_z),
        (0.24, 0.66, 0.030),
        materials[CREAM],
        bevel=0.008,
    )
    geom.box(
        "bookshelf_bracket",
        (-half + 0.05, 0.88, shelf_z - 0.035),
        (0.04, 0.50, 0.045),
        materials[CREAM],
        bevel=0.008,
    )
    book_colors = [
        "book_red", "book_blue", "book_yellow", "book_green",
        "book_lilac", "book_orange", "book_pink",
    ]
    rng = random.Random(5)
    offset = 0.0
    for index in range(9):
        width = rng.uniform(0.028, 0.042)
        height = rng.uniform(0.120, 0.175)
        geom.box(
            f"miniature_book_{index:02d}",
            (-half + 0.11 - offset - width / 2.0, 0.88, shelf_z + 0.015 + height / 2.0),
            (width, rng.uniform(0.17, 0.21), height),
            materials[book_colors[index % len(book_colors)]],
            bevel=0.004,
        )
        offset += width + 0.005

    created["basket"] = geom.ellipsoid(
        "wicker_basket",
        (-1.10, 0.80, 0.175),
        (0.255, 0.215, 0.175),
        materials["wicker"],
        28,
        16,
    )
    geom.ellipsoid(
        "basket_cloth",
        (-1.10, 0.80, 0.310),
        (0.205, 0.170, 0.085),
        materials[CREAM],
        24,
        14,
    )
    for index in range(3):
        geom.box(
            f"stacked_pillow_{index:02d}",
            (-1.20, 0.30 - index * 0.014, 0.055 + index * 0.085),
            (0.44 - index * 0.022, 0.36 - index * 0.022, 0.082),
            materials[CREAM],
            bevel=0.032,
            segments=4,
        )
    # The bed lies flat on the floor rather than standing up like a tyre.
    created["pet_bed"] = geom.torus(
        "pet_bed",
        (-0.96, -0.12, 0.055),
        0.180,
        0.055,
        materials[CREAM],
        (0.0, 0.0, 0.0),
        major_segments=30,
        minor_segments=14,
    )
    geom.ellipsoid(
        "pet_bed_cushion",
        (-0.96, -0.12, 0.035),
        (0.150, 0.140, 0.040),
        materials[CREAM],
        24,
        12,
    )

    # --- right of the room -------------------------------------------------
    side_table_z = 0.44
    geom.box(
        "side_table_top",
        (1.22, 0.86, side_table_z),
        (0.52, 0.46, 0.035),
        materials[CREAM],
        bevel=0.010,
    )
    for dx, dy in ((-0.20, -0.17), (0.20, -0.17), (-0.20, 0.17), (0.20, 0.17)):
        geom.cylinder(
            f"side_table_leg_{dx}_{dy}",
            (1.22 + dx, 0.86 + dy, side_table_z / 2.0),
            0.018,
            side_table_z,
            materials[CREAM],
            12,
        )
    created["cereal_bowl"] = geom.ellipsoid(
        "cereal_bowl",
        (1.10, 0.80, side_table_z + 0.075),
        (0.130, 0.130, 0.065),
        materials["bowl"],
        28,
        16,
    )
    rng = random.Random(19)
    cereal = geom.MeshBuilder()
    for index in range(26):
        angle = rng.uniform(0.0, math.tau)
        radius = rng.uniform(0.0, 0.095)
        position = (
            1.10 + math.cos(angle) * radius,
            0.80 + math.sin(angle) * radius,
            side_table_z + 0.125 + rng.uniform(0.0, 0.030),
        )
        size = rng.uniform(0.014, 0.024)
        geom.ellipsoid(
            f"cereal_piece_{index:02d}",
            position,
            (size, size, size),
            materials[rng.choice(["cereal_pink", "cereal_yellow", "cereal_blue", "cereal_green"])],
            8,
            5,
        )
    created["cereal"] = cereal.build("cereal_pieces", [materials["cereal_pink"]], smooth=True)

    geom.box(
        "plant_pot",
        (1.40, 0.94, side_table_z + 0.085),
        (0.150, 0.150, 0.170),
        materials["pot"],
        bevel=0.012,
    )
    rng = random.Random(91)
    leaves = geom.MeshBuilder()
    for index in range(13):
        angle = rng.uniform(0.0, math.tau)
        reach = rng.uniform(0.05, 0.15)
        height = rng.uniform(0.16, 0.34)
        geom.spindle(
            leaves,
            (1.40, 0.94, side_table_z + 0.16),
            (1.40 + math.cos(angle) * reach, 0.94 + math.sin(angle) * reach, side_table_z + height),
            0.017,
            sides=4,
        )
    leaves.build("plant_leaves", [materials["leaf"]], smooth=True)

    # The wind chime and its note, hanging on the right.
    chime_x, chime_y = 0.92, 0.40
    geom.poly_tube(
        "chime_cord",
        [(chime_x, chime_y, config.ROOM_HEIGHT - 0.06), (chime_x, chime_y, 1.94)],
        0.0055,
        materials["cord"],
        bevel_resolution=2,
    )
    created["chime_glass"] = geom.ellipsoid(
        "chime_glass",
        (chime_x, chime_y, 1.87),
        (0.090, 0.090, 0.105),
        materials["chime_glass"],
        28,
        16,
    )
    geom.ellipsoid(
        "chime_bead",
        (chime_x, chime_y, 2.00),
        (0.026, 0.026, 0.026),
        materials["chime_bead"],
        16,
        8,
    )
    geom.poly_tube(
        "chime_tag_cord",
        [(chime_x, chime_y, 1.80), (chime_x + 0.050, chime_y - 0.010, 1.66)],
        0.0032,
        materials["cord"],
        bevel_resolution=2,
    )
    geom.box(
        "chime_note",
        (chime_x + 0.055, chime_y - 0.012, 1.615),
        (0.058, 0.006, 0.080),
        materials["note"],
        bevel=0.004,
    )

    # --- toys on the floor --------------------------------------------------
    for index, (x, y, radius, kind) in enumerate(
        [
            (1.16, 0.06, 0.075, "toy_ball_pink"),
            (1.30, -0.06, 0.068, "toy_ball_green"),
            (0.98, -0.14, 0.058, "toy_ball_blue"),
        ]
    ):
        geom.ellipsoid(
            f"toy_ball_{index:02d}",
            (x, y, radius),
            (radius, radius, radius),
            materials[kind],
            24,
            12,
        )
    geom.ellipsoid(
        "orange_marble",
        (-1.22, -0.66, 0.055),
        (0.055, 0.055, 0.055),
        materials["orange_ball"],
        20,
        12,
    )
    return created
def set_materials() -> dict[str, bpy.types.Material]:
    """Materials for the room."""
    rainbow, rainbow_strength = mats.rainbow_ball_material(
        "rainbow ball", config.BALL_CENTER
    )
    return {
        WALL: mats.principled("room wall", (0.615, 0.645, 0.680), 0.90),
        FLOOR: mats.principled("room floor", (0.700, 0.705, 0.715), 0.74),
        CREAM: mats.principled("cream white", (0.820, 0.812, 0.790), 0.72),
        "sky_outside": mats.principled("outside sky", (0.520, 0.720, 0.900), 0.95),
        "leaf_mass": mats.principled("leaf canopy", (0.330, 0.560, 0.240), 0.78),
        "trunk": mats.principled("tree trunk", (0.300, 0.250, 0.210), 0.88),
        "wicker": mats.woven_material("wicker basket", (0.640, 0.500, 0.330)),
        "pot": mats.principled("plant pot", (0.900, 0.885, 0.850), 0.55),
        "leaf": mats.principled("plant leaf", (0.300, 0.560, 0.300), 0.60),
        "bowl": mats.principled("cereal bowl", (0.880, 0.855, 0.810), 0.28),
        "cord": mats.principled("chime cord", (0.520, 0.500, 0.470), 0.70),
        "chime_glass": mats.glass_material("chime glass", (0.84, 0.90, 0.96)),
        "chime_bead": mats.glass_material("chime bead", (0.30, 0.60, 0.90)),
        "note": mats.principled("blue paper note", (0.480, 0.640, 0.820), 0.85),
        "orange_ball": mats.principled("orange marble", (0.920, 0.480, 0.100), 0.38),
        "toy_ball_pink": mats.principled("toy ball pink", (0.880, 0.520, 0.560), 0.28),
        "toy_ball_green": mats.principled("toy ball green", (0.520, 0.780, 0.560), 0.28),
        "toy_ball_blue": mats.principled("toy ball blue", (0.520, 0.640, 0.860), 0.28),
        "cereal_pink": mats.principled("cereal pink", (0.900, 0.520, 0.560), 0.42),
        "cereal_yellow": mats.principled("cereal yellow", (0.930, 0.820, 0.340), 0.42),
        "cereal_blue": mats.principled("cereal blue", (0.460, 0.600, 0.880), 0.42),
        "cereal_green": mats.principled("cereal green", (0.560, 0.780, 0.420), 0.42),
        "book_red": mats.principled("book red", (0.760, 0.260, 0.260), 0.70),
        "book_blue": mats.principled("book blue", (0.280, 0.450, 0.740), 0.70),
        "book_yellow": mats.principled("book yellow", (0.900, 0.760, 0.280), 0.70),
        "book_green": mats.principled("book green", (0.380, 0.640, 0.400), 0.70),
        "book_lilac": mats.principled("book lilac", (0.640, 0.480, 0.760), 0.70),
        "book_orange": mats.principled("book orange", (0.900, 0.540, 0.240), 0.70),
        "book_pink": mats.principled("book pink", (0.900, 0.520, 0.640), 0.70),
        "rainbow": rainbow,
        "rainbow_strength": rainbow_strength,
    }
