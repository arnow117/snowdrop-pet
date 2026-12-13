"""The hamster: a hand made plush toy photographed in macro.

Edition 2 treats the character as a sewn object rather than a sculpted
one. The flesh coloured parts are flocked fabric rather than bare plastic,
the toe splits are embroidered lines rather than beads, the nose and the
smile are stitched thread, and the panel seams carry short stitches.

The substrate under the coat carries the same colour gradient as the coat
itself, so the few places where the pile thins out do not flash a bare
blue patch under a cream belly.

Geometry decisions here are driven by one rule: every feature is placed
by computing where it meets the surface it belongs to, never by eyeballing
a coordinate.
"""

from __future__ import annotations

import math
from typing import Sequence

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

from . import config, fur, geom, mats

Vec3 = tuple[float, float, float]

# --- body layout ----------------------------------------------------------
BODY_CENTER = (0.0, 0.03, 0.52)
BODY_AXES = (0.58, 0.44, 0.52)
HEAD_CENTER = (0.0, -0.02, 1.035)
HEAD_AXES = (0.545, 0.415, 0.475)
MUZZLE_CENTER = (0.0, -0.355, 0.905)
MUZZLE_AXES = (0.150, 0.090, 0.108)
EAR_CENTER = (0.395, 0.005, 1.415)
EAR_AXES = (0.160, 0.078, 0.175)
CHEEK_CENTER = (0.315, -0.250, 0.960)
CHEEK_AXES = (0.205, 0.125, 0.165)

# The two arms are deliberately not a mirror of each other: the left one
# reaches under the ball while the right one comes round the front of it.
SHOULDER_LEFT = (-0.44, 0.00, 0.76)
SHOULDER_RIGHT = (0.44, 0.00, 0.78)
PAW_CENTER_LEFT = (-0.145, -0.530, 0.320)
PAW_CENTER_RIGHT = (0.170, -0.655, 0.545)
PAW_AXES = (0.098, 0.088, 0.058)
ARM_RADIUS = 0.115
# The forearms are elongated ellipses, so their origin is the midpoint
# between the shoulder and the hand.
ARM_CENTER_LEFT = tuple(
    (Vector(SHOULDER_LEFT) + Vector(PAW_CENTER_LEFT)) / 2.0
)
ARM_CENTER_RIGHT = tuple(
    (Vector(SHOULDER_RIGHT) + Vector(PAW_CENTER_RIGHT)) / 2.0
)

FOOT_CENTER_LEFT = (-0.285, -0.215, 0.082)
FOOT_CENTER_RIGHT = (0.285, -0.255, 0.082)
FOOT_AXES = (0.165, 0.215, 0.082)
TAIL_CENTER = (0.0, 0.400, 0.285)
TAIL_AXES = (0.125, 0.095, 0.115)

EYE_DIRECTION = (0.4205, -0.8409, 0.3404)
EYE_RADIUS = 0.100
EYE_SETBACK = 0.026
EYE_CLEARANCE = 0.116          # keeps strands off the glass bead
LID_RADIUS = 0.098

BLUE_FUR = (0.355, 0.545, 0.700)
BLUE_FUR_ALT = (0.395, 0.585, 0.725)
CREAM_FUR = (0.935, 0.920, 0.885)
GUARD_FUR = (0.470, 0.650, 0.775)
PEACH_FUR = (0.870, 0.690, 0.660)


def _rotate(offset: Vec3, rotation: Vec3) -> Vector:
    """Apply an XYZ Euler rotation to a local offset."""
    return Euler(rotation, "XYZ").to_matrix() @ Vector(offset)


def eye_frames() -> list[tuple[Vector, Vector, Vector]]:
    """Surface point, outward normal and eye centre for both eyes."""
    frames = []
    for side in (-1, 1):
        direction = Vector((EYE_DIRECTION[0] * side, EYE_DIRECTION[1], EYE_DIRECTION[2]))
        point, normal = geom.ellipsoid_surface(HEAD_CENTER, HEAD_AXES, direction)
        frames.append((point, normal, point - normal * EYE_SETBACK))
    return frames


def _on_surface(
    center: Vec3, axes: Vec3, directions: Sequence[Sequence[float]], offset: float = 0.003
) -> list[tuple[float, float, float]]:
    """Points lying just proud of an ellipsoid, in order."""
    points = []
    for direction in directions:
        point, normal = geom.ellipsoid_surface(center, axes, direction)
        points.append(tuple(point + normal * offset))
    return points


def _stitch_line(
    name: str,
    center: Vec3,
    axes: Vec3,
    direction: Sequence[float],
    material: bpy.types.Material,
    radius: float = 0.0045,
    length: float = 0.060,
) -> bpy.types.Object:
    """A short embroidered groove, used for the toe splits."""
    point, normal = geom.ellipsoid_surface(center, axes, direction)
    tangent = normal.cross(Vector((0.0, 0.0, 1.0)))
    if tangent.length < 1e-4:
        tangent = normal.cross(Vector((1.0, 0.0, 0.0)))
    tangent.normalize()
    start = point - tangent * (length / 2.0) + normal * 0.0015
    end = point + tangent * (length / 2.0) + normal * 0.0015
    return geom.poly_tube(name, [tuple(start), tuple(end)], radius, material, bevel_resolution=2)


def _seam_with_stitches(
    name: str,
    center: Vec3,
    axes: Vec3,
    directions: Sequence[Sequence[float]],
    material: bpy.types.Material,
    radius: float = 0.0038,
    stitch_length: float = 0.020,
) -> tuple[bpy.types.Object, list[bpy.types.Object]]:
    """A panel seam with short stitches crossing it."""
    points = _on_surface(center, axes, directions, offset=0.0035)
    seam = geom.poly_tube(name, points, radius, material, bevel_resolution=2)
    stitches = []
    for index in range(1, len(points) - 1, 2):
        base = Vector(points[index])
        tangent = (Vector(points[index + 1]) - Vector(points[index - 1])).normalized()
        across = base - Vector(center)
        across = across - tangent * across.dot(tangent)
        if across.length < 1e-5:
            continue
        across.normalize()
        start = base - across * (stitch_length / 2.0)
        end = base + across * (stitch_length / 2.0)
        stitches.append(
            geom.poly_tube(
                f"{name} stitch {index}",
                [tuple(start), tuple(end)],
                radius * 0.72,
                material,
                bevel_resolution=1,
            )
        )
    return seam, stitches


def _limb(
    name: str,
    start: Vec3,
    end: Vec3,
    radius: float,
    material: bpy.types.Material,
    flatten: float = 0.85,
) -> bpy.types.Object:
    """An elongated ellipse running between two joints."""
    start_v, end_v = Vector(start), Vector(end)
    direction = end_v - start_v
    length = direction.length
    obj = geom.ellipsoid(
        name,
        tuple((start_v + end_v) / 2.0),
        (radius, radius * flatten, length / 2.0 + radius * 0.75),
        material,
        28,
        16,
    )
    obj.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
    return obj


def build(materials: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    """Assemble the character and return the objects the stage needs."""
    created: dict[str, bpy.types.Object] = {}

    body = geom.ellipsoid("hamster body", BODY_CENTER, BODY_AXES, materials["skin_body"], 64, 32)
    head = geom.ellipsoid("hamster head", HEAD_CENTER, HEAD_AXES, materials["skin_head"], 64, 32)
    created["body"] = body
    created["head"] = head

    muzzle = geom.ellipsoid("hamster muzzle", MUZZLE_CENTER, MUZZLE_AXES, materials["skin_light"])
    created["muzzle"] = muzzle

    cheeks = {}
    ears = {}
    for side in (-1, 1):
        cheek = geom.ellipsoid(
            f"hamster cheek {side}",
            (CHEEK_CENTER[0] * side, CHEEK_CENTER[1], CHEEK_CENTER[2]),
            CHEEK_AXES,
            materials["skin_cream"],
            40,
            20,
        )
        cheek.rotation_euler = (0.0, -0.22 * side, 0.0)
        cheeks[side] = cheek
        created[f"cheek_{side}"] = cheek

        rotation = (-0.10, 0.26 * side, 0.0)
        ear = geom.ellipsoid(
            f"hamster ear {side}",
            (EAR_CENTER[0] * side, EAR_CENTER[1], EAR_CENTER[2]),
            EAR_AXES,
            materials["skin_blue"],
            36,
            18,
            rotation,
        )
        ears[side] = ear
        created[f"ear_{side}"] = ear

        inner_offset = _rotate((0.0, -0.050, 0.004), rotation)
        inner = geom.ellipsoid(
            f"hamster inner ear {side}",
            (
                EAR_CENTER[0] * side + inner_offset.x,
                EAR_CENTER[1] + inner_offset.y,
                EAR_CENTER[2] + inner_offset.z,
            ),
            (0.108, 0.032, 0.122),
            materials["skin_pink"],
            32,
            16,
            rotation,
        )
        created[f"inner_ear_{side}"] = inner

        # A running stitch just inside the rim of the ear.
        rim_points = []
        for step in np.linspace(-1.15, 1.15, 9):
            angle = math.pi / 2.0 + float(step) * 1.05
            local = Vector(
                (
                    0.132 * math.cos(angle) * side,
                    -0.060,
                    0.140 * math.sin(angle),
                )
            )
            rim_points.append(
                tuple(
                    Vector((EAR_CENTER[0] * side, EAR_CENTER[1], EAR_CENTER[2]))
                    + _rotate(tuple(local), rotation)
                )
            )
        rim = geom.poly_tube(
            f"hamster ear rim stitch {side}",
            rim_points,
            0.0032,
            materials["thread_seam"],
            bevel_resolution=2,
        )
        created[f"ear_rim_{side}"] = rim

    # --- eyes -------------------------------------------------------------
    frames = eye_frames()
    for side, (point, normal, center) in zip((-1, 1), frames):
        eye = geom.ellipsoid(
            f"hamster eye {side}",
            tuple(center),
            (EYE_RADIUS, EYE_RADIUS, EYE_RADIUS),
            materials["eye"],
            48,
            24,
        )
        created[f"eye_{side}"] = eye

        # The sleeping eye is not a lid bolted on top. It is a shallow
        # patch of the same velvet, flush with the face, with the closed
        # eye stitched onto it.
        lid_center = point - normal * 0.008
        lid = geom.ellipsoid(
            f"hamster closed lid {side}",
            tuple(lid_center),
            (LID_RADIUS, LID_RADIUS, 0.022),
            materials["skin_head"],
            40,
            20,
        )
        lid.rotation_euler = normal.to_track_quat("Z", "Y").to_euler()
        created[f"closed_lid_{side}"] = lid

        tangent = normal.cross(Vector((0.0, 0.0, 1.0)))
        if tangent.length < 1e-4:
            tangent = normal.cross(Vector((1.0, 0.0, 0.0)))
        tangent.normalize()
        bitangent = normal.cross(tangent).normalized()
        lash_points = []
        for step in np.linspace(-1.0, 1.0, 13):
            x = 0.072 * float(step)
            y = -0.021 * (1.0 - float(step) ** 2)
            inside = 1.0 - (x / LID_RADIUS) ** 2 - (y / LID_RADIUS) ** 2
            height = 0.022 * math.sqrt(max(0.04, inside))
            lash_points.append(
                tuple(lid_center + tangent * x + bitangent * y + normal * height * 0.98)
            )
        lash = geom.poly_tube(
            f"hamster lash {side}", lash_points, 0.0074, materials["lash"], bevel_resolution=3
        )
        created[f"lash_{side}"] = lash

        # The pile is pressed down where the thread runs, so the strand
        # sample is kept out of a narrow band along the line.
        rotation_matrix = normal.to_track_quat("Z", "Y").to_matrix()
        centre_array = np.array(lid_center, dtype=np.float64)

        def _away_from_thread(points, rot=rotation_matrix, origin=centre_array):
            delta = points - origin
            local = delta @ rot
            x = local[:, 0]
            y = local[:, 1]
            arc = -0.021 * (1.0 - np.clip(np.abs(x) / 0.072, 0.0, 1.0) ** 2)
            return ~((np.abs(x) < 0.082) & (np.abs(y - arc) < 0.017))

        created[f"lid_keep_{side}"] = _away_from_thread  # type: ignore[assignment]

    # --- nose and mouth ---------------------------------------------------
    nose_point, nose_normal = geom.ellipsoid_surface(MUZZLE_CENTER, MUZZLE_AXES, (0.0, -0.92, 0.39))
    nose = geom.ellipsoid(
        "hamster nose",
        tuple(nose_point + nose_normal * 0.005),
        (0.046, 0.022, 0.026),
        materials["thread_nose"],
        32,
        16,
    )
    created["nose"] = nose

    # The mouth is a Y: one stem down to the centre of the muzzle that
    # splits into a left and a right smile. The two arms are built as
    # separate strokes that share the stem, so no line ever jumps straight
    # across the face and disappears into the muzzle.
    stem_directions = [
        (0.0, -0.99, 0.14),
        (0.0, -0.965, -0.06),
        (0.0, -0.925, -0.28),
        (0.0, -0.895, -0.42),
    ]
    left_directions = [
        (0.0, -0.895, -0.42),
        (-0.26, -0.935, -0.28),
        (-0.44, -0.925, -0.10),
        (-0.52, -0.905, 0.06),
    ]
    right_directions = [
        (0.0, -0.895, -0.42),
        (0.26, -0.935, -0.28),
        (0.44, -0.925, -0.10),
        (0.52, -0.905, 0.06),
    ]

    def _on_muzzle(directions: list[tuple[float, float, float]]) -> list[tuple[float, float, float]]:
        return _on_surface(MUZZLE_CENTER, MUZZLE_AXES, directions, offset=0.0022)

    mouth = geom.poly_tube(
        "hamster mouth stem",
        _on_muzzle(stem_directions),
        0.0050,
        materials["thread_mouth"],
        bevel_resolution=2,
    )
    created["mouth"] = mouth
    for side, directions in ((-1, left_directions), (1, right_directions)):
        arm = geom.poly_tube(
            f"hamster mouth smile {side}",
            _on_muzzle(directions),
            0.0050,
            materials["thread_mouth"],
            bevel_resolution=2,
        )
        created[f"mouth_smile_{side}"] = arm

    # --- arms, paws, feet -------------------------------------------------
    ball_center = config.BALL_CENTER
    paw_centers = {-1: PAW_CENTER_LEFT, 1: PAW_CENTER_RIGHT}
    shoulders = {-1: SHOULDER_LEFT, 1: SHOULDER_RIGHT}
    for side in (-1, 1):
        arm = _limb(
            f"hamster forearm {side}",
            shoulders[side],
            paw_centers[side],
            ARM_RADIUS,
            materials["skin_body"],
        )
        created[f"arm_{side}"] = arm

        # The wrist: a flattened pad that runs out to the ball.
        paw = geom.ellipsoid(
            f"hamster paw {side}",
            paw_centers[side],
            PAW_AXES,
            materials["skin_pink"],
            32,
            16,
        )
        created[f"paw_{side}"] = paw

        # Three soft finger ridges curling over the front of the ball.
        for finger in range(3):
            angle = math.radians(-24.0 + finger * 22.0)
            direction = Vector(
                (math.sin(angle) * side, -math.cos(angle), -0.16 + finger * 0.10)
            ).normalized()
            position = Vector(ball_center) + direction * (config.BALL_RADIUS - 0.016)
            digit = geom.ellipsoid(
                f"hamster finger {side} {finger}",
                tuple(position),
                (0.030, 0.055, 0.024),
                materials["skin_pink"],
                24,
                12,
            )
            digit.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
            geom.parent_keep_world(digit, paw)
            created[f"finger_{side}_{finger}"] = digit
            # A short stitch across each finger.
            seam = geom.poly_tube(
                f"hamster finger stitch {side} {finger}",
                [
                    tuple(position - direction * 0.012 + Vector((0, 0, 0.022))),
                    tuple(position + direction * 0.016 + Vector((0, 0, 0.022))),
                ],
                0.0030,
                materials["thread_mouth"],
                bevel_resolution=1,
            )
            geom.parent_keep_world(seam, paw)
            created[f"finger_stitch_{side}_{finger}"] = seam

        foot = geom.ellipsoid(
            f"hamster foot {side}",
            (FOOT_CENTER_LEFT if side < 0 else FOOT_CENTER_RIGHT),
            FOOT_AXES,
            materials["skin_pink"],
            32,
            16,
            (0.0, 0.08 * side, 0.11 * side),
        )
        created[f"foot_{side}"] = foot
        for split in (-1, 1):
            direction = Vector((0.80 * split, -0.46, 0.38)).normalized()
            line = _stitch_line(
                f"hamster toe split {side} {split}",
                (FOOT_CENTER_LEFT if side < 0 else FOOT_CENTER_RIGHT),
                FOOT_AXES,
                tuple(direction),
                materials["thread_mouth"],
                radius=0.0042,
                length=0.060,
            )
            created[f"toe_split_{side}_{split}"] = line

    tail = geom.ellipsoid("hamster tail", TAIL_CENTER, TAIL_AXES, materials["skin_cream"], 28, 14)
    created["tail"] = tail

    # --- panel seams ------------------------------------------------------
    seam_stitches: dict[int, list[bpy.types.Object]] = {}
    for side in (-1, 1):
        seam_directions = [
            (0.62 * side, 0.16, 0.60),
            (0.70 * side, 0.02, 0.30),
            (0.74 * side, -0.10, 0.02),
            (0.72 * side, -0.16, -0.26),
        ]
        seam, stitches = _seam_with_stitches(
            f"hamster head seam {side}",
            HEAD_CENTER,
            HEAD_AXES,
            seam_directions,
            materials["thread_seam"],
        )
        created[f"seam_{side}"] = seam
        seam_stitches[side] = stitches
        for index, stitch in enumerate(stitches):
            created[f"seam_stitch_{side}_{index}"] = stitch

    # --- fur --------------------------------------------------------------
    body_exclusions = [
        (ball_center, 0.250),
        (PAW_CENTER_LEFT, 0.140),
        (PAW_CENTER_RIGHT, 0.150),
        (MUZZLE_CENTER, 0.122),
        ((CHEEK_CENTER[0], CHEEK_CENTER[1], CHEEK_CENTER[2]), 0.185),
        ((-CHEEK_CENTER[0], CHEEK_CENTER[1], CHEEK_CENTER[2]), 0.185),
    ]
    for variant in (0, 1, 2):
        body_fur = fur.build_fur(
            f"hamster body fur {variant}",
            body,
            materials["fur_body"] if variant == 0 else materials["fur_body_alt"],
            132000,
            0.047 if variant < 2 else 0.086,
            seed=11 + variant * 7,
            flow=(0.0, 0.0, -1.0),
            flow_center=BODY_CENTER,
            flow_outward=0.42,
            flow_strength=0.80,
            noise_scale=3.2,
            noise_strength=0.34,
            exclude_spheres=body_exclusions,
            variant=variant,
            variant_count=3,
        )
        geom.parent_keep_world(body_fur, body)

    head_exclusions = [
        (MUZZLE_CENTER, 0.118),
        ((CHEEK_CENTER[0], CHEEK_CENTER[1], CHEEK_CENTER[2]), 0.180),
        ((-CHEEK_CENTER[0], CHEEK_CENTER[1], CHEEK_CENTER[2]), 0.180),
        ((EAR_CENTER[0], EAR_CENTER[1], EAR_CENTER[2]), 0.150),
        ((-EAR_CENTER[0], EAR_CENTER[1], EAR_CENTER[2]), 0.150),
    ]
    eye_rules = []
    for _, _, eye_center in frames:
        eye_rules.append(
            lambda points, centre=np.array(eye_center), radius=EYE_CLEARANCE: (
                np.linalg.norm(points - centre, axis=1) > radius
            )
        )
    for variant in (0, 1, 2):
        head_fur = fur.build_fur(
            f"hamster head fur {variant}",
            head,
            materials["fur_head"] if variant == 0 else materials["fur_head_alt"],
            142000,
            0.040 if variant < 2 else 0.072,
            seed=31 + variant * 7,
            flow=(0.0, 0.0, -1.0),
            flow_center=HEAD_CENTER,
            flow_outward=0.38,
            flow_strength=0.80,
            noise_scale=3.6,
            noise_strength=0.32,
            exclude_spheres=head_exclusions,
            exclude_lambdas=eye_rules,
            variant=variant,
            variant_count=3,
        )
        geom.parent_keep_world(head_fur, head)

    # A few soft tufts on the crown instead of one long wire-like curl.
    for tuft in range(4):
        crown = fur.build_curl(
            f"hamster crown tuft {tuft}",
            head,
            materials["fur_blue"],
            300,
            0.046,
            seed=53 + tuft * 3,
            curl_strength=0.40,
            flow_strength=0.6,
            flow_center=HEAD_CENTER,
            flow_outward=0.4,
            region_mask=lambda points, t=tuft: points[:, 2] > (1.42 + 0.012 * t),
        )
        geom.parent_keep_world(crown, head)

    # Flocked fabric on the parts that were bare pink plastic.
    for side in (-1, 1):
        cheek_fur = fur.build_fur(
            f"hamster cheek fur {side}",
            cheeks[side],
            materials["fur_cream"],
            9000,
            0.036,
            seed=61 + side,
            flow=(0.0, 0.0, -1.0),
            flow_center=(CHEEK_CENTER[0] * side, CHEEK_CENTER[1], CHEEK_CENTER[2]),
            flow_outward=0.5,
            flow_strength=0.7,
            noise_scale=4.5,
        )
        geom.parent_keep_world(cheek_fur, cheeks[side])
        ear_fur = fur.build_fur(
            f"hamster ear fur {side}",
            ears[side],
            materials["fur_blue"],
            2400,
            0.017,
            seed=71 + side,
            flow=(0.0, 0.0, -1.0),
            flow_center=(EAR_CENTER[0] * side, EAR_CENTER[1], EAR_CENTER[2]),
            flow_outward=0.6,
            flow_strength=0.65,
        )
        geom.parent_keep_world(ear_fur, ears[side])
        inner = bpy.data.objects[f"hamster inner ear {side}"]
        inner_fur = fur.build_fur(
            f"hamster inner ear fuzz {side}",
            inner,
            materials["fur_pink"],
            1100,
            0.010,
            seed=81 + side,
            flow=(0.0, 0.0, -1.0),
            flow_strength=0.4,
        )
        geom.parent_keep_world(inner_fur, inner)
        arm_fur = fur.build_fur(
            f"hamster arm fur {side}",
            created[f"arm_{side}"],
            materials["fur_body"],
            11000,
            0.034,
            seed=91 + side,
            flow=(0.0, 0.0, -1.0),
            flow_center=shoulders[side],
            flow_outward=0.45,
            flow_strength=0.75,
            noise_scale=4.0,
            exclude_spheres=[(ball_center, 0.235)],
        )
        geom.parent_keep_world(arm_fur, created[f"arm_{side}"])

        # Short plush on the paws and feet.
        paw_fur = fur.build_fur(
            f"hamster paw fuzz {side}",
            created[f"paw_{side}"],
            materials["fur_peach"],
            1800,
            0.011,
            seed=111 + side,
            flow=(0.0, 0.0, -1.0),
            flow_strength=0.45,
            thickness=0.65,
        )
        geom.parent_keep_world(paw_fur, created[f"paw_{side}"])
        foot_fur = fur.build_fur(
            f"hamster foot fuzz {side}",
            created[f"foot_{side}"],
            materials["fur_peach"],
            1800,
            0.011,
            seed=121 + side,
            flow=(0.0, 0.0, -1.0),
            flow_strength=0.45,
            thickness=0.65,
        )
        geom.parent_keep_world(foot_fur, created[f"foot_{side}"])

    muzzle_fur = fur.build_fur(
        "hamster muzzle fuzz",
        muzzle,
        materials["fur_cream"],
        6000,
        0.013,
        seed=131,
        flow=(0.0, 0.0, -1.0),
        flow_center=MUZZLE_CENTER,
        flow_outward=0.5,
        flow_strength=0.65,
        thickness=0.6,
        # The embroidered nose and smile must stay clear of the pile.
        exclude_spheres=[
            ((0.0, -0.446, 0.937), 0.062),
            ((0.0, -0.442, 0.893), 0.058),
            ((0.062, -0.438, 0.902), 0.048),
            ((-0.062, -0.438, 0.902), 0.048),
        ],
    )
    geom.parent_keep_world(muzzle_fur, muzzle)

    tail_fur = fur.build_fur(
        "hamster tail fur",
        tail,
        materials["fur_cream"],
        3200,
        0.028,
        seed=101,
        flow=(0.0, 0.0, -1.0),
        flow_strength=0.6,
    )
    geom.parent_keep_world(tail_fur, tail)

    # The closed eyelid carries the same velvet as the face, and the pile
    # is pressed down either side of the embroidered line.
    for side in (-1, 1):
        lid = created[f"closed_lid_{side}"]
        lid_fur = fur.build_fur(
            f"hamster closed lid fuzz {side}",
            lid,
            materials["fur_blue"],
            4200,
            0.013,
            seed=141 + side,
            flow=(0.0, 0.0, -1.0),
            flow_strength=0.55,
            thickness=0.65,
            exclude_lambdas=[created[f"lid_keep_{side}"]],
        )
        geom.parent_keep_world(lid_fur, lid)
        created[f"closed_lid_fuzz_{side}"] = lid_fur

    # --- hierarchy --------------------------------------------------------
    body = created["body"]
    head = created["head"]
    geom.parent_keep_world(head, body)
    for side in (-1, 1):
        for name in (
            f"cheek_{side}",
            f"ear_{side}",
            f"inner_ear_{side}",
            f"eye_{side}",
            f"closed_lid_{side}",
            f"lash_{side}",
            f"seam_{side}",
            f"ear_rim_{side}",
        ):
            geom.parent_keep_world(created[name], head)
        for index, stitch in enumerate(seam_stitches[side]):
            geom.parent_keep_world(stitch, created[f"seam_{side}"])
        for name in (f"arm_{side}", f"paw_{side}", f"foot_{side}"):
            geom.parent_keep_world(created[name], body)
        for split in (-1, 1):
            geom.parent_keep_world(
                created[f"toe_split_{side}_{split}"], created[f"foot_{side}"]
            )
    for name in ("muzzle", "nose", "mouth", "mouth_smile_-1", "mouth_smile_1"):
        geom.parent_keep_world(created[name], head)
    geom.parent_keep_world(created["tail"], body)
    return created


def character_materials() -> dict[str, bpy.types.Material]:
    """Materials used by the character, built as a self-contained set."""
    body_gradient = [
        (BLUE_FUR, ()),
        (CREAM_FUR, (("Z", 0.66, 0.36), ("Y", 0.04, -0.19))),
    ]
    head_gradient = [
        (BLUE_FUR, ()),
        (CREAM_FUR, (("Z", 1.20, 0.98), ("Y", -0.02, -0.26))),
    ]
    return {
        # Substrates: the same gradient as the coat, so thin pile never
        # flashes a bare blue patch under a cream belly.
        "skin_body": mats.substrate_material("hamster body skin", body_gradient),
        "skin_head": mats.substrate_material("hamster head skin", head_gradient),
        "skin_cream": mats.plush_material("hamster cream skin", CREAM_FUR),
        "skin_blue": mats.plush_material("hamster blue skin", BLUE_FUR),
        "skin_pink": mats.plush_material("hamster paw skin", PEACH_FUR, roughness=0.86),
        "skin_light": mats.plush_material(
            "hamster muzzle skin", (0.905, 0.875, 0.845), bump_scale=420.0, bump_strength=0.5
        ),
        # Hair coats that sit on top of them.
        "fur_body": mats.hair_material("hamster body hair", BLUE_FUR, body_gradient),
        "fur_body_alt": mats.hair_material(
            "hamster body hair alt", BLUE_FUR_ALT, body_gradient
        ),
        "fur_head": mats.hair_material("hamster head hair", BLUE_FUR, head_gradient),
        "fur_head_alt": mats.hair_material(
            "hamster head hair alt", BLUE_FUR_ALT, head_gradient
        ),
        "fur_cream": mats.hair_material("hamster cream hair", CREAM_FUR),
        "fur_blue": mats.hair_material("hamster blue hair", BLUE_FUR),
        "fur_pink": mats.hair_material("hamster pink hair", PEACH_FUR),
        "fur_peach": mats.hair_material("hamster peach hair", PEACH_FUR),
        "fur_guard": mats.hair_material("hamster guard hair", GUARD_FUR),
        # Thread work.
        "thread_nose": mats.thread_material("embroidered nose", (0.72, 0.36, 0.38)),
        "thread_mouth": mats.thread_material("embroidered mouth", (0.26, 0.14, 0.14)),
        "thread_seam": mats.thread_material("panel seam thread", (0.80, 0.80, 0.78)),
        "socket": mats.substrate_material(
            "hamster eyelid velvet",
            [(BLUE_FUR, ()), (BLUE_FUR_ALT, (("Z", 0.9, 0.5),))],
            bump_scale=380.0,
            bump_strength=0.5,
        ),
        "lash": mats.thread_material("closed eye thread", (0.17, 0.09, 0.08)),
        "eye": mats.eye_material("hamster eye"),
    }
