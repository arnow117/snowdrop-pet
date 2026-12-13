"""The snowdrop hamster.

Rebuilt from the user's own frames. The body and the head are one
continuous surface swept from horizontal cross sections and then sculpted:
the pear shaped lower body rises into the wide mochi head with no neck,
and the cheek pouches, the shallow eye sockets, the muzzle and the smile
are all displaced into that same surface.

The colour is a two tone split taken from the reference frame: cream on
the viewer's left of the face and across the belly, sky blue over the
crown, the viewer's right and the back.
"""

from __future__ import annotations

import math
from typing import Sequence

import bpy
import numpy as np
from mathutils import Euler, Vector

from . import config, fur, geom, mats

Vec3 = tuple[float, float, float]

# The swept profile: (z, half width, half depth, centre y).
RINGS: list[tuple[float, float, float, float]] = [
    (0.000, 0.420, 0.340, 0.000),
    (0.045, 0.500, 0.395, -0.010),
    (0.150, 0.575, 0.443, -0.015),
    (0.300, 0.638, 0.482, -0.015),
    (0.450, 0.656, 0.495, -0.015),
    (0.600, 0.630, 0.478, -0.020),
    (0.700, 0.594, 0.440, -0.026),
    (0.775, 0.540, 0.394, -0.010),
    (0.810, 0.487, 0.354, -0.005),
    (0.838, 0.444, 0.339, -0.020),
    (0.857, 0.485, 0.410, -0.075),
    (0.890, 0.555, 0.440, -0.105),
    (0.953, 0.586, 0.450, -0.100),
    (1.025, 0.595, 0.450, -0.083),
    (1.130, 0.562, 0.440, -0.080),
    (1.200, 0.502, 0.419, -0.090),
    (1.300, 0.435, 0.380, -0.085),
    (1.385, 0.373, 0.345, -0.075),
    (1.460, 0.296, 0.280, -0.060),
    (1.520, 0.215, 0.182, -0.050),
    (1.560, 0.110, 0.090, -0.040),
    (1.580, 0.050, 0.042, -0.034),
]

BLUE = (0.120, 0.470, 0.760)
CREAM = (0.750, 0.720, 0.680)
PINK = (0.840, 0.310, 0.380)


def _bump(
    centre: Vec3, radius: Vec3, amplitude: float
) -> tuple[Sequence[float], Sequence[float], float]:
    return (centre, radius, amplitude)


def build(materials: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    """Assemble the character and return the objects the stage needs."""
    created: dict[str, bpy.types.Object] = {}

    # --- the one continuous body and head ---------------------------------
    bumps = [
        # Cheek pouches bulging forward and out at the lower sides of the
        # face: this is what separates the head from the body.
        _bump((0.340, -0.330, 1.010), (0.215, 0.205, 0.185), 0.042),
        _bump((-0.340, -0.330, 1.010), (0.215, 0.205, 0.185), 0.042),
        # The jaw tucks back in and the top of the body draws in, so the
        # head sits on the shoulders with a shadow between them.
        _bump((0.0, -0.415, 0.862), (0.290, 0.215, 0.095), -0.020),
        _bump((0.0, -0.330, 0.790), (0.400, 0.280, 0.130), -0.016),
        # The two cream muzzle mounds. They cover the upper half of the
        # mouth so only a crescent of it stays open.
        _bump((0.072, -0.452, 1.038), (0.098, 0.098, 0.082), 0.032),
        _bump((-0.072, -0.452, 1.038), (0.098, 0.098, 0.082), 0.032),
        # Shallow eye sockets, and a soft ridge above each eye.
        _bump((0.205, -0.420, 1.200), (0.088, 0.080, 0.070), -0.004),
        _bump((-0.205, -0.420, 1.200), (0.088, 0.080, 0.070), -0.004),
        _bump((0.205, -0.400, 1.268), (0.100, 0.075, 0.052), 0.006),
        _bump((-0.205, -0.400, 1.268), (0.100, 0.075, 0.052), 0.006),
        # The mouth hollow sits low: the muzzle mounds cover its upper half
        # and leave a smiling crescent.
        _bump((0.0, -0.478, 0.978), (0.140, 0.090, 0.042), -0.020),
        _bump((0.140, -0.440, 0.998), (0.062, 0.062, 0.040), 0.010),
        _bump((-0.140, -0.440, 0.998), (0.062, 0.062, 0.040), 0.010),
    ]
    body = geom.sculpted_lathe(
        "hamster body and head",
        RINGS,
        segments=72,
        bumps=bumps,
        material=materials["skin"],
        subdiv=2,
    )
    created["body"] = body

    # --- ears -------------------------------------------------------------
    for side in (-1, 1):
        rotation = (0.10, 0.42 * side, 0.18 * side)
        ear = geom.ellipsoid(
            f"hamster ear {side}",
            (config.EAR_X * side, -0.070, 1.448),
            (config.EAR_RADIUS, 0.052, config.EAR_RADIUS),
            materials["skin"],
            40,
            24,
            rotation,
        )
        created[f"ear_{side}"] = ear
        inner = geom.ellipsoid(
            f"hamster inner ear {side}",
            (config.EAR_X * side - 0.014 * side, -0.112, 1.452),
            (config.EAR_RADIUS * 0.62, 0.026, config.EAR_RADIUS * 0.62),
            materials["skin_pink"],
            36,
            20,
            rotation,
        )
        created[f"inner_ear_{side}"] = inner

    # --- eyes -------------------------------------------------------------
    eye_hits: list[tuple] = []
    for side in (-1, 1):
        origin = (config.EYE_X * side, -2.2, config.EYE_Z)
        location, normal = geom.ray_surface(body, origin, (0.0, 1.0, 0.0))
        if location is None or normal is None:
            raise RuntimeError("could not place the eye on the face")
        eye_hits.append((location, normal))
        centre = location - normal * 0.010
        eye = geom.ellipsoid(
            f"hamster eye {side}",
            tuple(centre),
            (0.046, 0.045, 0.050),
            materials["eye"],
            32,
            16,
        )
        # A slight teardrop: the outer corner sits a touch lower.
        eye.rotation_euler = (0.0, 0.10 * side, 0.0)
        created[f"eye_{side}"] = eye

        # The sleeping eye is a single gentle arc drawn where the open eye
        # was. No disc, no cap.
        tangent = normal.cross(Vector((0.0, 0.0, 1.0)))
        if tangent.length < 1e-4:
            tangent = normal.cross(Vector((1.0, 0.0, 0.0)))
        tangent.normalize()
        bitangent = normal.cross(tangent).normalized()
        arc_points = []
        for step in np.linspace(-1.0, 1.0, 11):
            x = 0.036 * float(step)
            y = -0.011 * (1.0 - float(step) ** 2)
            arc_points.append(
                tuple(location + tangent * x + bitangent * y + normal * 0.003)
            )
        arc = geom.poly_tube(
            f"hamster closed eye {side}",
            arc_points,
            0.0042,
            materials["lash"],
            bevel_resolution=3,
        )
        created[f"closed_eye_{side}"] = arc

    # --- nose -------------------------------------------------------------
    origin = (0.0, -2.2, config.NOSE_Z)
    location, normal = geom.ray_surface(body, origin, (0.0, 1.0, 0.0))
    if location is None or normal is None:
        raise RuntimeError("could not place the nose")
    nose_hit = location
    # A rounded wedge: wide at the top where it meets the muzzle, narrow
    # at the tip. Built from three rings so it reads as a soft triangle.
    nose_builder = geom.MeshBuilder()
    nose_centre = location + normal * 0.004
    nose_ring_radii = (0.016, 0.033, 0.053)
    nose_ring_heights = (-0.028, -0.006, 0.012, 0.026)
    segments = 24
    verts = []
    for radius, height in zip(nose_ring_radii, nose_ring_heights):
        for index in range(segments):
            angle = math.tau * index / segments
            verts.append(
                (
                    nose_centre.x + radius * math.cos(angle),
                    nose_centre.y - 0.012 + radius * math.sin(angle) * 0.66,
                    nose_centre.z + height,
                )
            )
    faces = []
    for ring in range(len(nose_ring_radii) - 1):
        base = ring * segments
        nxt = base + segments
        for index in range(segments):
            nxt_index = (index + 1) % segments
            faces.append((base + index, base + nxt_index, nxt + nxt_index, nxt + index))
    faces.append(tuple(range(segments - 1, -1, -1)))
    top = len(verts)
    verts.append((nose_centre.x, nose_centre.y - 0.002, nose_centre.z + 0.034))
    last = (len(nose_ring_radii) - 1) * segments
    for index in range(segments):
        faces.append((top, last + index, last + (index + 1) % segments))
    nose_builder.add(verts, faces)
    nose = nose_builder.build("hamster nose", [materials["skin_nose"]], smooth=True)
    created["nose"] = nose
    for side in (-1, 1):
        nostril = geom.ellipsoid(
            f"hamster nostril {side}",
            (nose_centre.x + side * 0.020, nose_centre.y - 0.026, nose_centre.z - 0.004),
            (0.011, 0.008, 0.009),
            materials["nostril"],
            12,
            8,
        )
        created[f"nostril_{side}"] = nostril

    # --- mouth: a real curved opening ------------------------------------
    # The mouth is a shell that follows the face: a proud upper lip line,
    # a recessed dark cavity and a lower lip that tucks back in. The
    # corners turn up, which is what makes it read as a smile.
    corner_x = 0.108
    t_values = np.linspace(-1.0, 1.0, 25)
    s_values = np.linspace(0.0, 1.0, 9)

    def _mouth_z_top(t: float) -> float:
        return 1.022 + 0.023 * t * t + 0.012 * math.exp(-((t / 0.22) ** 2))

    def _mouth_z_bottom(t: float) -> float:
        return 0.987 + 0.058 * t * t

    geom.refresh_depsgraph()
    columns = []
    for t in t_values:
        x = corner_x * float(t)
        z_top = _mouth_z_top(float(t))
        z_bottom = _mouth_z_bottom(float(t))
        top_hit, _ = geom.ray_surface(body, (x, -2.2, z_top), (0.0, 1.0, 0.0), update=False)
        bottom_hit, _ = geom.ray_surface(body, (x, -2.2, z_bottom), (0.0, 1.0, 0.0), update=False)
        if top_hit is None or bottom_hit is None:
            raise RuntimeError("could not trace the mouth onto the face")
        columns.append((x, z_top, z_bottom, top_hit.y, bottom_hit.y))

    middle = columns[len(columns) // 2]
    mouth_centre_point = Vector(
        (middle[0], (middle[3] + middle[4]) / 2.0, (middle[1] + middle[2]) / 2.0)
    )

    verts: list[tuple[float, float, float]] = []
    faces: list[tuple[int, ...]] = []
    tongue_faces: list[int] = []
    rows_count = len(s_values)
    for ci, (x, z_top, z_bottom, y_top, y_bottom) in enumerate(columns):
        t = float(t_values[ci])
        reach = 0.016 * (1.0 - 0.72 * abs(t) ** 3)
        for si, s in enumerate(s_values):
            z = z_top + (z_bottom - z_top) * float(s)
            y_surface = y_top + (y_bottom - y_top) * float(s)
            forward = reach * (1.0 - 0.80 * float(s) ** 0.5)
            verts.append((x, y_surface - forward, z))
    for ci in range(len(columns) - 1):
        for si in range(rows_count - 1):
            a = ci * rows_count + si
            b = (ci + 1) * rows_count + si
            faces.append((a, b, b + 1, a + 1))
            if si >= rows_count - 3 and abs(float(t_values[ci])) < 0.45:
                tongue_faces.append(len(faces) - 1)
    mouth = geom.mesh_object("hamster mouth", verts, faces, materials["mouth"], True)
    mouth.data.materials.append(materials["tongue"])
    for index in tongue_faces:
        mouth.data.polygons[index].material_index = 1
    created["mouth_interior"] = mouth

    # The wishing pose opens the mouth by dropping the lower edge, while the
    # upper lip stays exactly where it is.
    mouth.shape_key_add(name="Basis")
    open_key = mouth.shape_key_add(name="Open")
    for index, vertex in enumerate(verts):
        ci, si = divmod(index, rows_count)
        x, _, _, _, _ = columns[ci]
        s = float(s_values[si])
        weight = s ** 1.4
        across = max(0.0, 1.0 - (x / corner_x) ** 2)
        open_z = vertex[2] - 0.055 * weight * across
        surface, _ = geom.ray_surface(body, (x, -2.2, open_z), (0.0, 1.0, 0.0), update=False)
        open_y = min(vertex[1], surface.y - 0.055 * weight) if surface is not None else vertex[1] - 0.040 * weight
        open_key.data[index].co = (
            vertex[0],
            open_y,
            open_z,
        )
    created["mouth_open_key"] = open_key

    # The two cream muzzle pads press down on the upper lip.
    for side in (-1, 1):
        pad = geom.ellipsoid(
            f"hamster muzzle pad {side}",
            (side * 0.069, -0.500, 1.061),
            (0.080, 0.068, 0.046),
            materials["skin_cream"],
            28,
            16,
        )
        created[f"muzzle_pad_{side}"] = pad
        pad_fur = fur.build_fur(
            f"hamster muzzle pad fuzz {side}",
            pad,
            materials["fur_cream"],
            1400,
            0.009,
            seed=171 + side,
            flow=(0.0, 0.0, -1.0),
            flow_strength=0.5,
            thickness=0.55,
        )
        geom.parent_keep_world(pad_fur, pad)

    # --- arms and hands ---------------------------------------------------
    ball_center = config.BALL_CENTER
    for side in (-1, 1):
        # One long tilted arm runs from the shoulder to the palm, so the
        # limb is one soft form instead of two hard balls.
        shoulder = Vector((side * 0.430, -0.060, 0.720))
        palm_centre = Vector((side * 0.235, -0.754, 0.600))
        direction = palm_centre - shoulder
        arm = geom.ellipsoid(
            f"hamster arm {side}",
            tuple((shoulder + palm_centre) / 2.0),
            (0.128, 0.118, direction.length / 2.0 + 0.060),
            materials["skin"],
            32,
            18,
        )
        arm.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
        created[f"arm_{side}"] = arm

        palm = geom.ellipsoid(
            f"hamster hand {side}",
            tuple(palm_centre),
            (0.062, 0.058, 0.070),
            materials["skin_pink"],
            28,
            16,
        )
        created[f"hand_{side}"] = palm
        # Three short round fingers reach round to the front of the ball:
        # the ball's surface at x = 0.18 is at y = -0.82, so the finger
        # pads have to get at least that far forward to be seen.
        finger_heights = (-0.041, 0.0, 0.041)
        finger_lengths = (0.041, 0.047, 0.043)
        finger_angles = (-0.38, -0.30, -0.22)
        for finger in range(3):
            # The finger pads sit at known points on the front of the ball,
            # so they are visible from the camera and really touch it.
            finger_centre = Vector(
                (
                    side * 0.202,
                    -0.822,
                    config.BALL_CENTER[2] + finger_heights[finger],
                )
            )
            digit = geom.ellipsoid(
                f"hamster finger {side} {finger}",
                tuple(finger_centre),
                (finger_lengths[finger], 0.028, 0.023),
                materials["skin_pink"],
                20,
                12,
            )
            digit.rotation_euler = (0.0, 0.0, -side * 1.70)
            # Remember the grip in the palm's own frame, so the paw can be
            # reposed later without the fingers leaving the hand.
            # The finger is a child of the palm with its own local offset.
            # Parenting it again with a parent inverse would apply the
            # inverse twice and throw the finger off the hand.
            palm_inverse = geom.local_matrix(palm).inverted()
            digit["rest_offset"] = tuple(palm_inverse @ digit.location)
            digit["rest_rotation"] = tuple(digit.rotation_euler)
            digit.parent = palm
            digit.matrix_parent_inverse.identity()
            created[f"finger_{side}_{finger}"] = digit
        # A soft pink pad on the palm, so the paw reads as a paw and not a
        # closed fist.
        pad_centre = Vector((palm_centre.x, palm_centre.y - 0.030, palm_centre.z))
        pad = geom.ellipsoid(
            f"hamster palm pad {side}",
            tuple(pad_centre),
            (0.042, 0.024, 0.048),
            materials["skin_pink"],
            24,
            14,
        )
        pad_inverse = geom.local_matrix(palm).inverted()
        pad["rest_offset"] = tuple(pad_inverse @ pad_centre)
        pad.parent = palm
        pad.matrix_parent_inverse.identity()
        pad.location = pad["rest_offset"]
        created[f"palm_pad_{side}"] = pad

    # --- feet -------------------------------------------------------------
    for side in (-1, 1):
        foot = geom.ellipsoid(
            f"hamster foot {side}",
            (side * 0.330, -0.288, 0.056),
            (0.148, 0.192, 0.062),
            materials["skin_pink"],
            28,
            16,
        )
        created[f"foot_{side}"] = foot
        for toe in range(3):
            angle = math.radians(-24.0 + toe * 24.0)
            position = (
                side * 0.330 + side * math.sin(angle) * 0.086,
                -0.470 + abs(math.sin(angle)) * 0.022 + (0.024 if toe % 2 else 0.0),
                0.042,
            )
            digit = geom.ellipsoid(
                f"hamster toe {side} {toe}",
                position,
                (0.040, 0.052, 0.042),
                materials["skin_pink"],
                20,
                12,
            )
            created[f"toe_{side}_{toe}"] = digit

    # --- the double curl on the crown -------------------------------------
    # The signature curl: a heart of fine blue hair standing in the plane
    # of the face, the way the reference shows it.
    heart_points = []
    for step in np.linspace(0.0, math.tau, 72):
        t = float(step)
        x = 0.108 * math.sin(t) ** 3
        z = 0.062 * (
            math.cos(t)
            - 0.5 * math.cos(2 * t)
            - 0.25 * math.cos(3 * t)
            - 0.125 * math.cos(4 * t)
        )
        heart_points.append((x, -0.075, 1.632 + z))
    curl = geom.poly_tube(
        "hamster crown curl",
        heart_points,
        0.0075,
        materials["fur_blue"],
        bevel_resolution=4,
    )
    created["curl"] = curl
    curl_fur = fur.build_fur(
        "hamster crown curl fur",
        curl,
        materials["fur_blue"],
        3200,
        0.013,
        seed=211,
        flow=(0.0, 0.0, 1.0),
        flow_strength=0.45,
        thickness=0.8,
    )
    geom.parent_keep_world(curl_fur, curl)

    # --- fur --------------------------------------------------------------
    # The nose and the mouth stay clear of the pile so the embroidery
    # reads, and the fur does not grow over the glass eyes.
    face_clear = [
        (tuple(nose_hit), 0.056),
    ]
    # Small elliptical covers instead of one big ball, so the mouth corners
    # and the chin keep their fine pile.
    face_clear_ellipses = [
        ((0.069, -0.500, 1.061), (0.074, 0.052, 0.042)),
        ((-0.069, -0.500, 1.061), (0.074, 0.052, 0.042)),
        ((mouth_centre_point.x, mouth_centre_point.y, mouth_centre_point.z - 0.010), (0.095, 0.055, 0.040)),
    ]
    ear_clear = [
        ((config.EAR_X, 0.010, config.EAR_Z), 0.165),
        ((-config.EAR_X, 0.010, config.EAR_Z), 0.165),
    ]
    eye_clear = [(tuple(hit[0]), 0.061) for hit in eye_hits]
    body_fur = fur.build_fur(
        "hamster body fur",
        body,
        materials["fur"],
        132000,
        0.020,
        seed=11,
        flow=(0.0, 0.0, -1.0),
        flow_center=(0.0, 0.0, 0.52),
        flow_outward=0.68,
        flow_strength=0.78,
        noise_scale=3.4,
        noise_strength=0.26,
        exclude_spheres=face_clear + ear_clear + eye_clear,
    exclude_ellipsoids=face_clear_ellipses,
    )
    geom.parent_keep_world(body_fur, body)

    guard_fur = fur.build_guard_hair(
        "hamster guard hair",
        body,
        materials["fur_guard"],
        26000,
        0.030,
        seed=23,
        flow=(0.0, 0.0, -1.0),
        flow_center=(0.0, 0.0, 0.52),
        flow_outward=0.68,
        flow_strength=0.78,
        noise_scale=3.4,
        noise_strength=0.26,
        thickness=0.8,
        exclude_spheres=face_clear + ear_clear + eye_clear,
    exclude_ellipsoids=face_clear_ellipses,
    )
    geom.parent_keep_world(guard_fur, body)

    for side in (-1, 1):
        arm_fur = fur.build_fur(
            f"hamster arm fur {side}",
            created[f"arm_{side}"],
            materials["fur"],
            5200,
            0.017,
            seed=151 + side,
            flow=(0.0, 0.0, -1.0),
            flow_center=(side * 0.34, -0.42, 0.66),
            flow_outward=0.55,
            flow_strength=0.70,
            exclude_spheres=[((side * 0.235, -0.754, 0.600), 0.090)],
        )
        geom.parent_keep_world(arm_fur, created[f"arm_{side}"])
        ear_fur = fur.build_fur(
            f"hamster ear fur {side}",
            created[f"ear_{side}"],
            materials["fur"],
            2600,
            0.015,
            seed=161 + side,
            flow=(0.0, 0.0, -1.0),
            flow_center=(side * config.EAR_X, 0.0, config.EAR_Z),
            flow_outward=0.60,
            flow_strength=0.65,
        )
        geom.parent_keep_world(ear_fur, created[f"ear_{side}"])

    # --- whiskers ---------------------------------------------------------
    for side in (-1, 1):
        for index in range(3):
            z = 1.055 - index * 0.022
            start_hit, _ = geom.ray_surface(body, (side * 0.115, -2.2, z), (0.0, 1.0, 0.0), update=False)
            if start_hit is None:
                raise RuntimeError("could not place a whisker on the face")
            start = (side * 0.115, start_hit.y - 0.018, z)
            end = (side * (0.310 + index * 0.022), start_hit.y - 0.025, z - 0.025 - index * 0.012)
            middle = (
                (start[0] + end[0]) / 2.0,
                (start[1] + end[1]) / 2.0 - 0.020,
                (start[2] + end[2]) / 2.0,
            )
            whisker = geom.poly_tube(
                f"hamster whisker {side} {index}",
                [start, middle, end],
                0.0008,
                materials["whisker"],
                bevel_resolution=2,
            )
            created[f"whisker_{side}_{index}"] = whisker

    # --- hierarchy --------------------------------------------------------
    # Everything the face wears travels with the body, and the limbs form a
    # chain from the shoulder out to the fingertips.
    body = created["body"]
    for name in (
        "nose", "mouth_interior", "curl",
    ):
        geom.parent_keep_world(created[name], body)
    for side in (-1, 1):
        for name in (
            f"ear_{side}", f"inner_ear_{side}", f"eye_{side}",
            f"closed_eye_{side}", f"foot_{side}",
        ):
            geom.parent_keep_world(created[name], body)
        for toe in range(3):
            geom.parent_keep_world(created[f"toe_{side}_{toe}"], created[f"foot_{side}"])
        for index in range(3):
            geom.parent_keep_world(created[f"whisker_{side}_{index}"], body)
        geom.parent_keep_world(created[f"arm_{side}"], body)
        geom.parent_keep_world(created[f"hand_{side}"], body)
        geom.parent_keep_world(created[f"muzzle_pad_{side}"], body)
        geom.parent_keep_world(created[f"nostril_{side}"], body)
    return created


def character_materials() -> dict[str, bpy.types.Material]:
    """Materials for the character."""
    return {
        "skin": mats.plush_hamster_material("hamster skin", BLUE, CREAM, PINK),
        "skin_blue": mats.plush_material("hamster blue skin", BLUE),
        "skin_cream": mats.plush_material("hamster cream skin", CREAM),
        "skin_pink": mats.plush_material("hamster pink skin", PINK),
        "skin_nose": mats.plush_material("hamster nose", (0.80, 0.28, 0.33), roughness=0.45),
        "nostril": mats.plush_material("hamster nostril", (0.52, 0.14, 0.19), roughness=0.50),
        "fur": mats.hair_hamster_material("hamster hair", BLUE, CREAM, PINK),
        "fur_blue": mats.hair_material("hamster blue hair", BLUE),
        "fur_cream": mats.hair_material("hamster cream hair", CREAM),
        "fur_guard": mats.hair_hamster_material(
            "hamster guard hair", (0.185, 0.520, 0.800), (0.800, 0.775, 0.735), PINK
        ),
        "mouth": mats.principled("mouth interior", (0.115, 0.028, 0.036), 0.48),
        "tongue": mats.principled("tongue", (0.230, 0.038, 0.048), 0.55),
        "lip": mats.plush_material("upper lip", (0.820, 0.430, 0.450), roughness=0.50),
        "whisker": mats.principled("whisker", (0.94, 0.93, 0.90), 0.45),
        "lash": mats.principled("closed eye line", (0.22, 0.13, 0.14), 0.45),
        "eye": mats.eye_material("hamster eye"),
    }
