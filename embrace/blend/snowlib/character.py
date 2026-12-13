"""The white and blue squirrel.

The body and the head are one continuous surface swept from horizontal
cross sections and then sculpted, so the jaw flows into the chest without
the straight dark line that used to cut the old build in two.  The ears,
eyes, lids, arms, paws, feet and the heart curl are separate parts, each
one able to move on its own.

The face is not modelled twice: the nose and the mouth live in the
photographic projection, and the only thing built over them is the eyeball
and the lid that closes over it.
"""

from __future__ import annotations

import math
from typing import Sequence

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

from . import config, fur, geom, materials

Vec3 = tuple[float, float, float]

# Where each finger sits on the ball: the angle away from the side of the
# ball towards the front, and the elevation above the ball's centre.  The
# three are spread vertically along the ball's edge, so they read as three
# fingers rather than one small block.
FINGER_SWEEP = (0.50, 0.58, 0.49)
FINGER_RISE = (-0.27, 0.0, 0.27)


def _bump(centre: Vec3, radius: Vec3, amplitude: float):
    return (centre, radius, amplitude)


def limb_pose(side: int, ball_center: Sequence[float], ball_radius: float) -> dict:
    """The paw that cups the ball, and the fingers that press its edge.

    The palm sits just below and beside the ball so the ball reads as
    having weight, and each finger lies along the ball's own surface at a
    slightly different angle, so the tips press the edge instead of
    standing in a neat row.
    """
    centre = Vector(ball_center)
    palm = centre + Vector((side * 0.228, -0.045, -0.070))
    fingers = []
    for index in range(3):
        sweep = FINGER_SWEEP[index]
        rise = FINGER_RISE[index]
        normal = Vector(
            (
                side * math.cos(sweep) * math.cos(rise),
                -math.sin(sweep) * math.cos(rise),
                math.sin(rise),
            )
        ).normalized()
        tangent = Vector(
            (-side * math.sin(sweep) * math.cos(rise), -math.cos(sweep) * math.cos(rise), 0.0)
        ).normalized()
        position = centre + normal * (ball_radius - 0.008)
        fingers.append({"position": position, "normal": normal, "tangent": tangent})
    return {"palm": palm, "fingers": fingers}


def tilt_limb_pose(side: int, ball_center: Sequence[float], ball_radius: float) -> dict:
    """The guarding pose.

    The fingers are placed by exactly the same surface formula as the front
    pose, on the same sphere, so the two poses cannot disagree about where
    the ball's edge is; only the numbers change.  The left paw comes up
    under the ball and holds it from the lower left, and the right paw
    closes around the ball from the outside.

    The finger pads sit on the ball's own surface, a hair inside it, so the
    tips press the edge instead of hovering near it.
    """
    centre = Vector(ball_center)
    if side < 0:
        palm_offset = (-0.183, -0.060, -0.136)
        sweeps = (0.58, 0.66, 0.56)
        rises = (-0.80, -0.54, -0.295)
    else:
        palm_offset = (0.219, -0.056, -0.059)
        sweeps = (0.51, 0.63, 0.50)
        rises = (-0.31, -0.048, 0.235)
    palm = centre + Vector(palm_offset)
    fingers = []
    for index in range(3):
        sweep = sweeps[index]
        rise = rises[index]
        normal = Vector(
            (
                side * math.cos(sweep) * math.cos(rise),
                -math.sin(sweep) * math.cos(rise),
                math.sin(rise),
            )
        ).normalized()
        tangent = Vector(
            (-side * math.sin(sweep) * math.cos(rise), -math.cos(sweep) * math.cos(rise), 0.0)
        ).normalized()
        position = centre + normal * (ball_radius - 0.003)
        fingers.append({"position": position, "normal": normal, "tangent": tangent})
    return {"palm": palm, "fingers": fingers}


def place_arm(
    arm: bpy.types.Object,
    shoulder: Sequence[float],
    palm_position: Vector,
    rest_length: float = config.ARM_REST_LENGTH,
) -> None:
    """Draw the forearm from the shoulder to the palm.

    The arm stretches from the length it was built at, so it does not
    change size just because the paw has moved.
    """
    start = Vector(shoulder)
    direction = palm_position - start
    rotation = direction.to_track_quat("Z", "Y").to_euler()
    arm.location = (start + palm_position) / 2.0
    arm.rotation_euler = rotation
    arm.scale = (
        1.0,
        1.0,
        (direction.length / 2.0 + 0.070) / (rest_length / 2.0 + 0.070),
    )


def face_depth() -> float:
    """How far the face is from the lens, read off the swept profile."""
    best = min(config.RINGS, key=lambda ring: abs(ring[0] - config.EYE_Z))
    front = best[3] - best[2]
    return config.CAMERA_POSITION[1] * -1.0 + front


def build(
    materials_by_name: dict[str, bpy.types.Material],
    plate_camera,
    eye_hits: Sequence[dict],
    fur_scale: float = 1.0,
) -> dict[str, object]:
    """Assemble the squirrel and return every part the stage needs."""
    created: dict[str, object] = {}

    # --- the one continuous body and head ---------------------------------
    # The eyes are found on the plate, so the sockets are cut where the
    # photograph says the eyes are and not where a guess put them.
    depth = face_depth()
    eye_points = []
    for hit in eye_hits:
        world = plate_camera.from_ndc_top(hit["u"], hit["v"], depth)
        eye_points.append({"hit": hit, "world": world})

    bumps = [
        # The cheek pouches bulge forward and out, which is what separates
        # the head from the body without a neck.
        _bump((0.430, -0.190, 1.085), (0.250, 0.240, 0.210), 0.030),
        _bump((-0.430, -0.190, 1.085), (0.250, 0.240, 0.210), 0.030),
        # The jaw tucks back and the shoulders draw in, so the head settles
        # on the chest instead of sitting on it.
        _bump((0.0, -0.330, 0.905), (0.360, 0.290, 0.100), -0.013),
        _bump((0.0, -0.300, 0.830), (0.360, 0.290, 0.090), -0.007),
        # The chest carries the weight of the ball.
        _bump((0.0, -0.250, 0.660), (0.420, 0.330, 0.190), 0.014),
        # The muzzle swells around the painted nose, so the nose reads as a
        # nose in three dimensions rather than a picture on a flat face.
        _bump((0.0, -0.330, 1.072), (0.145, 0.115, 0.090), 0.017),
        # The mouth hollow sits low, under the muzzle.
        _bump((0.0, -0.335, 1.026), (0.080, 0.070, 0.036), -0.009),
    ]
    for entry in eye_points:
        world = entry["world"]
        _bump((world.x, world.y + 0.020, world.z), (0.105, 0.095, 0.088), -0.005)
        _bump((world.x, world.y + 0.045, world.z + 0.062), (0.110, 0.085, 0.048), 0.007)

    body = geom.sculpted_lathe(
        "squirrel body and head",
        config.RINGS,
        segments=96,
        material=materials_by_name["skin"],
        subdiv=0,
    )
    # Subdivide first, then sculpt, so the cheeks and the eye sockets keep
    # their shape instead of being smoothed away again.
    geom.subdivide(body, 1)
    geom.apply_bumps(body, bumps)
    created["body"] = body

    # --- ears -------------------------------------------------------------
    for side in (-1, 1):
        rotation = (0.12, config.EAR_TILT * side, 0.16 * side)
        ear = geom.ellipsoid(
            f"squirrel ear {side}",
            (config.EAR_X * side, config.EAR_Y, config.EAR_Z),
            (config.EAR_RADIUS, config.EAR_DEPTH, config.EAR_HEIGHT),
            materials_by_name["skin"],
            40,
            24,
            rotation,
        )
        created[f"ear_{side}"] = ear
        inner = geom.ellipsoid(
            f"squirrel inner ear {side}",
            (config.EAR_X * side - 0.012 * side, config.EAR_Y - 0.048, config.EAR_Z - 0.004),
            (config.EAR_RADIUS * 0.62, config.EAR_DEPTH * 0.55, config.EAR_HEIGHT * 0.66),
            materials_by_name["skin_pink"],
            36,
            20,
            rotation,
        )
        # The ear already carries the photographed inside of the ear, so the
        # separate pink plate would only show as a red disc on top of it.
        inner.hide_render = True
        inner.hide_viewport = True
        created[f"inner_ear_{side}"] = inner

    # --- eyes, lids and pupils -------------------------------------------
    # The bead is cast onto the finished surface, so it sits where the
    # photograph put the eye and not where a guess put it.
    bpy.context.view_layer.update()
    for index, entry in enumerate(eye_points):
        side = -1 if index == 0 else 1
        # Both eyes are the same size whatever the plate measures, so the
        # face cannot end up with one eye larger than the other.
        radius = config.EYE_RADIUS
        world = entry["world"]
        origin = Vector(plate_camera.position)
        direction = (world - origin).normalized()
        location, normal = geom.ray_surface(body, tuple(origin), tuple(direction), update=False)
        if location is None or normal is None:
            location = world
            normal = Vector((0.0, -1.0, 0.0))
        centre = location - normal * (radius * 0.30)
        eye = geom.ellipsoid(
            f"squirrel eye {side}",
            tuple(centre),
            (radius * 1.02, radius * 1.02, radius * 1.05),
            materials_by_name["eye"],
            36,
            20,
        )
        created[f"eye_{side}"] = eye
        created[f"eye_centre_{side}"] = tuple(centre)
        created[f"eye_normal_{side}"] = tuple(normal)
        created[f"eye_radius_{side}"] = radius
        # The browser needs to know where the bead sits and which way it
        # looks, so the numbers travel with the object.
        eye["centre"] = tuple(float(value) for value in centre)
        eye["normal"] = tuple(float(value) for value in normal)
        eye["radius"] = float(radius)

        # The pupil slides across the bead, which is what lets the gaze
        # follow the ball without a second eye being drawn on the face.
        pupil = geom.ellipsoid(
            f"squirrel pupil {side}",
            tuple(centre + normal * (radius * 0.62)),
            (radius * 0.44, radius * 0.44, radius * 0.28),
            materials_by_name["pupil"],
            24,
            14,
        )
        created[f"pupil_{side}"] = pupil
        # A dull black disc on a glossy black bead only reads as a grey
        # patch, so the bead is left clean and the pupil travels with the
        # browser build, where it is what carries the gaze.
        pupil.hide_render = True
        pupil.hide_viewport = True

        # The lid is a cap of a sphere just larger than the bead.  It is
        # tucked up above the eye while the eye is open, and it is kept
        # out of the picture: the photographed eye already carries the
        # lid's own edge, and a separate cap reads as a pale half moon.
        lid = geom.spherical_cap(
            f"squirrel lid {side}",
            tuple(centre),
            radius * 1.08,
            math.radians(62.0),
            materials_by_name["skin_lid"],
            36,
            8,
            direction=(0.0, -0.18, 0.98),
        )
        lid.hide_render = True
        lid.hide_viewport = True
        created[f"lid_{side}"] = lid
        created[f"lid_pivot_{side}"] = tuple(centre)

        # The small bright window in the eye, which is what makes the bead
        # look wet rather than printed.
        glint = geom.ellipsoid(
            f"squirrel glint {side}",
            tuple(centre + normal * (radius * 0.86) + Vector((-radius * 0.34, 0.0, radius * 0.30))),
            (radius * 0.17, radius * 0.17, radius * 0.12),
            materials_by_name["glint"],
            18,
            10,
        )
        created[f"glint_{side}"] = glint

    # --- arms and paws ---------------------------------------------------
    for side in (-1, 1):
        shoulder = Vector(config.SHOULDER[side])
        pose = limb_pose(side, config.BALL_CENTER, config.BALL_RADIUS)
        palm_position = pose["palm"]

        arm = geom.ellipsoid(
            f"squirrel arm {side}",
            tuple((shoulder + palm_position) / 2.0),
            (0.145, 0.135, config.ARM_REST_LENGTH / 2.0 + 0.070),
            materials_by_name["skin_neutral"],
            32,
            18,
        )
        created[f"arm_{side}"] = arm
        created[f"shoulder_{side}"] = tuple(shoulder)

        palm = geom.ellipsoid(
            f"squirrel paw {side}",
            tuple(palm_position),
            (config.PAW_RADIUS, config.PAW_RADIUS * 0.92, config.PAW_RADIUS * 1.02),
            materials_by_name["skin_cream"],
            28,
            16,
        )
        created[f"paw_{side}"] = palm

        for index, finger in enumerate(pose["fingers"]):
            normal = finger["normal"]
            tangent = finger["tangent"]
            side_axis = normal.cross(tangent).normalized()
            basis = Matrix((
                (tangent.x, side_axis.x, normal.x),
                (tangent.y, side_axis.y, normal.y),
                (tangent.z, side_axis.z, normal.z),
            ))
            # A long flat finger, so a length of it shows across the edge
            # of the ball instead of a small round dot.
            digit = geom.oriented_ellipsoid(
                f"squirrel finger {side} {index}",
                tuple(finger["position"]),
                (0.064, 0.031, 0.021),
                materials_by_name["skin_pink_soft"],
                22,
                12,
                basis,
            )
            created[f"finger_{side}_{index}"] = digit

    # --- feet and toes ----------------------------------------------------
    for side in (-1, 1):
        foot = geom.ellipsoid(
            f"squirrel foot {side}",
            (config.FOOT_X * side, config.FOOT_Y, config.FOOT_Z),
            config.FOOT_AXES,
            materials_by_name["skin_pink"],
            28,
            16,
        )
        created[f"foot_{side}"] = foot
        for toe in range(3):
            spread = (toe - 1) * 0.058
            position = (
                config.FOOT_X * side + spread * side,
                config.FOOT_Y - 0.148 + abs(spread) * 0.35,
                config.FOOT_Z + 0.004,
            )
            digit = geom.ellipsoid(
                f"squirrel toe {side} {toe}",
                position,
                (0.038, 0.050, 0.038),
                materials_by_name["skin_pink"],
                20,
                12,
            )
            created[f"toe_{side}_{toe}"] = digit

    # --- the heart curl on the crown --------------------------------------
    heart_points = []
    for step in np.linspace(0.0, math.tau, 84):
        t = float(step)
        x = 0.108 * math.sin(t) ** 3
        z = 0.066 * (
            math.cos(t)
            - 0.5 * math.cos(2 * t)
            - 0.25 * math.cos(3 * t)
            - 0.125 * math.cos(4 * t)
        )
        # The two lobes are not quite the same height, so the curl does not
        # read as a stamped metal heart.
        heart_points.append((x * 1.04, -0.062, config.CURL_Z + 0.026 + z))
    curl = geom.poly_tube(
        "squirrel heart curl",
        heart_points,
        0.0125,
        materials_by_name["skin_cream"],
        bevel_resolution=4,
    )
    created["curl"] = curl

    # --- whiskers ----------------------------------------------------------
    for side in (-1, 1):
        for index in range(3):
            z = 1.052 - index * 0.024
            start_hit, _ = geom.ray_surface(body, (side * 0.135, -2.2, z), (0.0, 1.0, 0.0), update=False)
            if start_hit is None:
                continue
            start = (side * 0.135, start_hit.y - 0.016, z)
            end = (side * (0.330 + index * 0.026), start_hit.y - 0.022, z - 0.028 - index * 0.012)
            middle = (
                (start[0] + end[0]) / 2.0,
                (start[1] + end[1]) / 2.0 - 0.020,
                (start[2] + end[2]) / 2.0,
            )
            whisker = geom.poly_tube(
                f"squirrel whisker {side} {index}",
                [start, middle, end],
                0.0008,
                materials_by_name["whisker"],
                bevel_resolution=2,
            )
            created[f"whisker_{side}_{index}"] = whisker

    return created


def character_materials(
    atlas_image: bpy.types.Image,
    blue: Vec3,
    cream: Vec3,
    pink: Vec3,
) -> dict[str, bpy.types.Material]:
    """Materials for the squirrel.

    The photographic projection may only go on the parts that carry
    projection UVs, which are the body and the ears.  The arms and the
    heart curl get the cream and blue coat instead, so they do not come
    out as one flat colour.
    """
    return {
        "skin": materials.photo_skin_material("squirrel skin", atlas_image, blue, cream),
        "skin_cream": materials.cream_skin_material("squirrel cream skin", blue, cream),
        "skin_pink": materials.plush_material("squirrel pink skin", pink),
        "skin_pink_soft": materials.plush_material(
            "squirrel soft pink",
            (min(1.0, pink[0] * 0.90 + 0.14), pink[1] * 0.86 + 0.12, pink[2] * 0.86 + 0.12),
            roughness=0.88,
        ),
        "glint": materials.glint_material("squirrel glint"),
        "skin_lid": materials.plush_material(
            "squirrel lid", (cream[0] * 0.97, cream[1] * 0.96, cream[2] * 0.95), roughness=0.88
        ),
        "fur": materials.hair_material("squirrel hair", blue, cream),
        "fur_blue": materials.flat_hair_material("squirrel blue hair", blue),
        "eye": materials.eye_material("squirrel eye"),
        "pupil": materials.pupil_material("squirrel pupil"),
        "whisker": materials.whisker_material("squirrel whisker"),
    }
