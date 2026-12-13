"""The hamster: a plush, round, pale blue-white character hugging a ball.

Geometry decisions here are driven by one rule: every feature is placed by
computing where it meets the surface it belongs to, never by eyeballing a
coordinate. Eyes are seated into the fur and the mouth line is swept along
the muzzle itself, which is what stops the face reading as floating parts.

The solid meshes carry a matte plush substrate and the hair curves carry a
separate coat on top; neither one is asked to fake the other.
"""

from __future__ import annotations

import math
from typing import Sequence

import bpy
import numpy as np
from mathutils import Euler, Vector

from . import config, fur, geom, mats

Vec3 = tuple[float, float, float]

# --- body layout ----------------------------------------------------------
BODY_CENTER = (0.0, 0.03, 0.52)
BODY_AXES = (0.58, 0.44, 0.52)
HEAD_CENTER = (0.0, -0.02, 1.035)
HEAD_AXES = (0.545, 0.415, 0.475)
MUZZLE_CENTER = (0.0, -0.360, 0.905)
MUZZLE_AXES = (0.150, 0.090, 0.108)
EAR_CENTER = (0.395, 0.005, 1.415)
EAR_AXES = (0.160, 0.078, 0.175)
CHEEK_CENTER = (0.315, -0.250, 0.960)
CHEEK_AXES = (0.205, 0.125, 0.165)
ARM_CENTER = (0.335, -0.375, 0.585)
ARM_AXES = (0.175, 0.165, 0.205)
PAW_CENTER = (0.195, -0.565, 0.555)
PAW_AXES = (0.084, 0.074, 0.100)
FOOT_CENTER = (0.285, -0.235, 0.082)
FOOT_AXES = (0.165, 0.215, 0.082)
TAIL_CENTER = (0.0, 0.400, 0.285)
TAIL_AXES = (0.125, 0.095, 0.115)

EYE_DIRECTION = (0.4205, -0.8409, 0.3404)
EYE_RADIUS = 0.100
EYE_SETBACK = 0.026

BLUE_FUR = (0.355, 0.545, 0.700)
CREAM_FUR = (0.935, 0.920, 0.885)
GUARD_FUR = (0.520, 0.690, 0.815)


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


def _outside_eye_axis(
    center: Vector, normal: Vector, radius: float
) -> "callable":
    """Keep-mask that keeps fur away from an eye without leaving a bald ring.

    A spherical exclusion around the eye centre always leaves a visible
    gap, because the eye centre sits inside the head. Testing the distance
    to the eye's own axis instead lets the fur reach the eyeball's rim.
    """
    axis = np.array(normal, dtype=np.float64)
    origin = np.array(center, dtype=np.float64)

    def keep(points: np.ndarray) -> np.ndarray:
        delta = points - origin
        along = delta @ axis
        perpendicular = np.linalg.norm(delta - along[:, None] * axis[None, :], axis=1)
        return perpendicular > radius

    return keep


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

        # The closed-eye version: a shallow dome plus a downward lash arc.
        closed_center = point - normal * 0.010
        closed = geom.ellipsoid(
            f"hamster closed lid {side}",
            tuple(closed_center),
            (0.098, 0.064, 0.046),
            materials["socket"],
            40,
            20,
        )
        closed.rotation_euler = normal.to_track_quat("Z", "Y").to_euler()
        created[f"closed_lid_{side}"] = closed

        tangent = normal.cross(Vector((0.0, 0.0, 1.0)))
        if tangent.length < 1e-4:
            tangent = normal.cross(Vector((1.0, 0.0, 0.0)))
        tangent.normalize()
        bitangent = normal.cross(tangent).normalized()
        lash_points = []
        for step in np.linspace(-1.0, 1.0, 11):
            x = 0.070 * float(step)
            y = -0.020 * (1.0 - float(step) ** 2)
            inside = 1.0 - (x / 0.098) ** 2 - (y / 0.064) ** 2
            height = 0.046 * math.sqrt(max(0.04, inside))
            lash_points.append(
                tuple(closed_center + tangent * x + bitangent * y + normal * height * 0.96)
            )
        lash = geom.poly_tube(
            f"hamster lash {side}", lash_points, 0.0034, materials["lash"], bevel_resolution=2
        )
        created[f"lash_{side}"] = lash

    # --- nose and mouth ---------------------------------------------------
    nose_point, nose_normal = geom.ellipsoid_surface(MUZZLE_CENTER, MUZZLE_AXES, (0.0, -0.92, 0.39))
    nose = geom.ellipsoid(
        "hamster nose",
        tuple(nose_point + nose_normal * 0.010),
        (0.044, 0.029, 0.031),
        materials["skin_nose"],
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
        points = []
        for direction in directions:
            point, normal = geom.ellipsoid_surface(MUZZLE_CENTER, MUZZLE_AXES, direction)
            points.append(tuple(point + normal * 0.0018))
        return points

    mouth = geom.poly_tube(
        "hamster mouth stem", _on_muzzle(stem_directions), 0.0052, materials["lash"], bevel_resolution=2
    )
    created["mouth"] = mouth
    for side, directions in ((-1, left_directions), (1, right_directions)):
        arm = geom.poly_tube(
            f"hamster mouth smile {side}",
            _on_muzzle(directions),
            0.0046,
            materials["lash"],
            bevel_resolution=2,
        )
        created[f"mouth_smile_{side}"] = arm

    # --- arms, paws, feet -------------------------------------------------
    ball_center = config.BALL_CENTER
    for side in (-1, 1):
        arm = geom.ellipsoid(
            f"hamster forearm {side}",
            (ARM_CENTER[0] * side, ARM_CENTER[1], ARM_CENTER[2]),
            ARM_AXES,
            materials["skin_body"],
            36,
            18,
            (0.12, 0.18 * side, 0.0),
        )
        created[f"arm_{side}"] = arm

        paw = geom.ellipsoid(
            f"hamster paw {side}",
            (PAW_CENTER[0] * side, PAW_CENTER[1], PAW_CENTER[2]),
            PAW_AXES,
            materials["skin_pink"],
            32,
            16,
        )
        created[f"paw_{side}"] = paw

        # Fingers curl over the front of the ball and belong to the paw, so
        # they rise with it when the hamster lifts the ball while asleep.
        for finger in range(3):
            direction = Vector((0.88 * side, -0.42, -0.22 + finger * 0.22))
            direction.normalize()
            position = Vector(ball_center) + direction * (config.BALL_RADIUS - 0.013)
            digit = geom.ellipsoid(
                f"hamster finger {side} {finger}",
                tuple(position),
                (0.032, 0.030, 0.038),
                materials["skin_pink"],
                20,
                10,
            )
            geom.parent_keep_world(digit, paw)
            created[f"finger_{side}_{finger}"] = digit

        foot = geom.ellipsoid(
            f"hamster foot {side}",
            (FOOT_CENTER[0] * side, FOOT_CENTER[1], FOOT_CENTER[2]),
            FOOT_AXES,
            materials["skin_pink"],
            32,
            16,
        )
        created[f"foot_{side}"] = foot
        for toe in range(3):
            geom.ellipsoid(
                f"hamster toe {side} {toe}",
                (
                    FOOT_CENTER[0] * side - side * 0.05 + side * toe * 0.052,
                    FOOT_CENTER[1] - 0.175,
                    FOOT_CENTER[2] - 0.058,
                ),
                (0.036, 0.044, 0.030),
                materials["skin_pink"],
                20,
                10,
            )

    tail = geom.ellipsoid("hamster tail", TAIL_CENTER, TAIL_AXES, materials["skin_cream"], 28, 14)
    created["tail"] = tail

    # --- fur --------------------------------------------------------------
    body_exclusions = [
        (ball_center, 0.250),
        ((ARM_CENTER[0], ARM_CENTER[1], ARM_CENTER[2]), 0.195),
        ((-ARM_CENTER[0], ARM_CENTER[1], ARM_CENTER[2]), 0.195),
        (MUZZLE_CENTER, 0.155),
        ((CHEEK_CENTER[0], CHEEK_CENTER[1], CHEEK_CENTER[2]), 0.185),
        ((-CHEEK_CENTER[0], CHEEK_CENTER[1], CHEEK_CENTER[2]), 0.185),
    ]
    body_fur = fur.build_fur(
        "hamster body fur",
        body,
        materials["fur_body"],
        24000,
        0.047,
        seed=11,
        flow=(0.0, -0.12, -1.0),
        flow_strength=0.4,
        exclude_spheres=body_exclusions,
    )
    guard_fur = fur.build_guard_hair(
        "hamster body guard hair",
        body,
        materials["fur_guard"],
        5200,
        0.062,
        seed=23,
        flow=(0.0, -0.12, -1.0),
        flow_strength=0.4,
        thickness=0.75,
        exclude_spheres=body_exclusions,
    )
    geom.parent_keep_world(body_fur, body)
    geom.parent_keep_world(guard_fur, body)

    head_exclusions = [
        (MUZZLE_CENTER, 0.150),
        ((CHEEK_CENTER[0], CHEEK_CENTER[1], CHEEK_CENTER[2]), 0.180),
        ((-CHEEK_CENTER[0], CHEEK_CENTER[1], CHEEK_CENTER[2]), 0.180),
        ((EAR_CENTER[0], EAR_CENTER[1], EAR_CENTER[2]), 0.150),
        ((-EAR_CENTER[0], EAR_CENTER[1], EAR_CENTER[2]), 0.150),
    ]
    eye_rules = [
        _outside_eye_axis(center, normal, EYE_RADIUS) for _, normal, center in frames
    ]
    head_fur = fur.build_fur(
        "hamster head fur",
        head,
        materials["fur_head"],
        27000,
        0.040,
        seed=31,
        flow=(0.0, -0.06, -1.0),
        flow_strength=0.35,
        exclude_spheres=head_exclusions,
        exclude_lambdas=eye_rules,
    )
    head_guard = fur.build_guard_hair(
        "hamster head guard hair",
        head,
        materials["fur_guard"],
        5600,
        0.055,
        seed=37,
        flow=(0.0, -0.06, -1.0),
        flow_strength=0.35,
        thickness=0.75,
        exclude_spheres=head_exclusions,
        exclude_lambdas=eye_rules,
    )
    geom.parent_keep_world(head_fur, head)
    geom.parent_keep_world(head_guard, head)

    crown = fur.build_curl(
        "hamster crown curl",
        head,
        materials["fur_blue"],
        1100,
        0.105,
        seed=53,
        region_mask=lambda points: points[:, 2] > 1.44,
    )
    geom.parent_keep_world(crown, head)

    for side in (-1, 1):
        cheek_fur = fur.build_fur(
            f"hamster cheek fur {side}",
            cheeks[side],
            materials["fur_cream"],
            5200,
            0.036,
            seed=61 + side,
            flow=(0.0, -0.25, -1.0),
            flow_strength=0.3,
        )
        geom.parent_keep_world(cheek_fur, cheeks[side])
        ear_fur = fur.build_fur(
            f"hamster ear fur {side}",
            ears[side],
            materials["fur_blue"],
            1400,
            0.017,
            seed=71 + side,
            flow=(0.0, 0.0, -1.0),
            flow_strength=0.2,
        )
        geom.parent_keep_world(ear_fur, ears[side])
        inner = bpy.data.objects[f"hamster inner ear {side}"]
        inner_fur = fur.build_fur(
            f"hamster inner ear fuzz {side}",
            inner,
            materials["fur_pink"],
            700,
            0.010,
            seed=81 + side,
            flow=(0.0, -0.6, -1.0),
            flow_strength=0.3,
        )
        geom.parent_keep_world(inner_fur, inner)
        arm_fur = fur.build_fur(
            f"hamster arm fur {side}",
            created[f"arm_{side}"],
            materials["fur_body"],
            4200,
            0.034,
            seed=91 + side,
            flow=(0.0, -0.35, -1.0),
            flow_strength=0.35,
            exclude_spheres=[(ball_center, 0.235)],
        )
        geom.parent_keep_world(arm_fur, created[f"arm_{side}"])

    tail_fur = fur.build_fur(
        "hamster tail fur",
        tail,
        materials["fur_cream"],
        2200,
        0.028,
        seed=101,
        flow=(0.0, 0.0, -1.0),
        flow_strength=0.2,
    )
    geom.parent_keep_world(tail_fur, tail)

    # --- hierarchy --------------------------------------------------------
    # The head rides on the body; the arms and paws belong to the body so a
    # sleeping head tilt does not drag them along.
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
        ):
            geom.parent_keep_world(created[name], head)
        for name in (f"arm_{side}", f"paw_{side}", f"foot_{side}"):
            geom.parent_keep_world(created[name], body)
    for name in ("muzzle", "nose", "mouth", "mouth_smile_-1", "mouth_smile_1"):
        geom.parent_keep_world(created[name], head)
    geom.parent_keep_world(created["tail"], body)
    return created


def character_materials() -> dict[str, bpy.types.Material]:
    """Materials used by the character, built as a self-contained set."""
    body_gradient = [
        (BLUE_FUR, ()),
        (CREAM_FUR, (("Z", 0.70, 0.40), ("Y", 0.06, -0.18))),
    ]
    head_gradient = [
        (BLUE_FUR, ()),
        (CREAM_FUR, (("Z", 1.20, 0.98), ("Y", -0.02, -0.26))),
    ]
    return {
        # Substrates for the solid meshes.
        "skin_body": mats.substrate_material("hamster body skin", body_gradient),
        "skin_head": mats.substrate_material("hamster head skin", head_gradient),
        "skin_cream": mats.substrate_material("hamster cream skin", [(CREAM_FUR, ())]),
        "skin_blue": mats.substrate_material("hamster blue skin", [(BLUE_FUR, ())]),
        # Hair coats that sit on top of them.
        "fur_body": mats.hair_material("hamster body hair", BLUE_FUR, body_gradient),
        "fur_head": mats.hair_material("hamster head hair", BLUE_FUR, head_gradient),
        "fur_cream": mats.hair_material("hamster cream hair", CREAM_FUR),
        "fur_blue": mats.hair_material("hamster blue hair", BLUE_FUR),
        "fur_pink": mats.hair_material("hamster pink hair", (0.86, 0.60, 0.60)),
        "fur_guard": mats.hair_material("hamster guard hair", GUARD_FUR),
        "skin_pink": mats.scale("hamster paw skin", (0.86, 0.60, 0.60), 0.42),
        "skin_light": mats.scale("hamster muzzle skin", (0.91, 0.88, 0.85), 0.48),
        "skin_nose": mats.scale("hamster nose", (0.80, 0.42, 0.45), 0.30),
        "socket": mats.scale("hamster closed eyelid", (0.66, 0.60, 0.60), 0.52),
        "lash": mats.principled("hamster lash line", (0.20, 0.09, 0.09), 0.42),
        "eye": mats.eye_material("hamster eye"),
    }
