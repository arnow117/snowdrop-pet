"""Keyed motion for the player.

The poses are real transforms on the real objects, so the player can play
them forwards and backwards. The main frames stay at 1-25, 30 and 31; the
motion clips live on their own frame ranges further along the timeline so
they never disturb them.

Every frame of every clip writes a complete rest pose first and then the
differences for that frame. Without that, a clip that only keyed the arms
would inherit the smile and the head tilt of whatever ran before it, and a
curve whose first key sits at frame 100 would leak a constant pose back
into the opening frames.

The limbs are always drawn from the shoulder to the palm, so the forearm
can never come away from the hand.
"""

from __future__ import annotations

import math
from typing import Sequence

import bpy
from mathutils import Euler, Vector

from . import character, config

Vec3 = tuple[float, float, float]

SHOULDER = {-1: (-0.430, -0.060, 0.720), 1: (0.430, -0.060, 0.720)}

# Where each clip lives on the timeline. The main frames keep 1-25, 30, 31.
CLIP_RANGES = {
    "hello": (100, 12),
    "idle": (200, 4),
    "blink": (300, 2),
    "nap": (400, 3),
    "chime": (500, 6),
    "roll": (600, 8),
}

# The pose the toy holds in the opening frame, and the pose it reaches
# with its paws up.
HUG_PALM = {-1: (-0.235, -0.754, 0.600), 1: (0.235, -0.754, 0.600)}
HUG_PALM_ROTATION = (0.0, 0.0, 0.0)
WISH_PALM = {-1: (-0.325, -0.754, 0.814), 1: (0.325, -0.754, 0.814)}
WISH_PALM_ROTATION = (0.0, 0.0, 0.0)

# The ball ends up on the floor to the left and in front, clear of the bed
# and of the body.
WISH_BALL = (-0.700, -0.885, config.BALL_RADIUS)

# Where each finger sits on the palm in the raised pose: spread across the
# palm, pointing up, with the pink pad facing the camera.
WISH_FINGER_OFFSET: dict[tuple[int, int], tuple[Vec3, Vec3]] = {}
for _side in (-1, 1):
    for _index, (_dx, _dz, _tilt) in enumerate(
        ((-0.032, 0.035, 0.15), (0.0, 0.043, 0.0), (0.032, 0.035, -0.15))
    ):
        WISH_FINGER_OFFSET[(_side, _index)] = (
            (_dx, -0.036, _dz),
            (0.0, -math.pi / 2.0, _tilt),
        )


def _euler(values: Sequence[float]) -> Euler:
    return Euler(values, "XYZ")


def _arm_transform(shoulder: Vec3, palm: Vec3) -> tuple[Vector, Euler]:
    """The forearm always spans from the shoulder to the palm."""
    start = Vector(shoulder)
    end = Vector(palm)
    direction = end - start
    rotation = direction.to_track_quat("Z", "Y").to_euler()
    return (start + end) / 2.0, rotation


def apply_limb(
    frame: int,
    side: int,
    palm_position: Vec3,
    palm_rotation: Sequence[float],
    created: dict[str, bpy.types.Object],
    fingers: dict[int, tuple[Vec3, Sequence[float]]] | None = None,
) -> None:
    """Place the forearm, the palm and the fingers for one frame."""
    shoulder = SHOULDER[side]
    arm = created[f"arm_{side}"]
    location, rotation = _arm_transform(shoulder, palm_position)
    arm.location = location
    arm.rotation_euler = rotation
    rest_length = (Vector(HUG_PALM[side]) - Vector(shoulder)).length
    pose_length = (Vector(palm_position) - Vector(shoulder)).length
    arm.scale = (1.0, 1.0, (pose_length + 0.12) / (rest_length + 0.12))
    arm.keyframe_insert("location", frame=frame)
    arm.keyframe_insert("rotation_euler", frame=frame)
    arm.keyframe_insert("scale", frame=frame)

    palm = created[f"hand_{side}"]
    palm.location = palm_position
    palm.rotation_euler = _euler(palm_rotation)
    palm.keyframe_insert("location", frame=frame)
    palm.keyframe_insert("rotation_euler", frame=frame)

    for index in range(3):
        digit = created[f"finger_{side}_{index}"]
        if fingers is not None:
            offset, finger_rotation = fingers[index]
        else:
            offset, finger_rotation = digit["rest_offset"], digit["rest_rotation"]
        digit.location = offset
        digit.rotation_euler = _euler(finger_rotation)
        digit.keyframe_insert("location", frame=frame)
        digit.keyframe_insert("rotation_euler", frame=frame)


def apply_head(frame: int, created: dict[str, bpy.types.Object], rotation: Sequence[float]) -> None:
    body = created["body"]
    body.rotation_euler = _euler(rotation)
    body.keyframe_insert("rotation_euler", frame=frame)


def apply_mouth(frame: int, created: dict[str, bpy.types.Object], openness: float) -> None:
    key = created["mouth_open_key"]
    key.value = openness
    key.keyframe_insert("value", frame=frame)


def apply_eyes(frame: int, created: dict[str, bpy.types.Object], openness: float) -> None:
    for side in (-1, 1):
        eye = created[f"eye_{side}"]
        eye.scale = (1.0, 1.0, max(0.06, openness))
        eye.keyframe_insert("scale", frame=frame)


def apply_ball(
    frame: int,
    ball: bpy.types.Object,
    position: Vec3,
    spin: float = 0.0,
) -> None:
    ball.location = position
    ball.rotation_euler = (0.0, spin, 0.0)
    ball.keyframe_insert("location", frame=frame)
    ball.keyframe_insert("rotation_euler", frame=frame)


def reset_pose(
    frame: int,
    created: dict[str, bpy.types.Object],
    ball: bpy.types.Object,
) -> None:
    """Write a complete rest pose, so nothing leaks in from another clip."""
    body = created["body"]
    body.scale = (1.0, 1.0, 1.0)
    body.keyframe_insert("scale", frame=frame)
    apply_head(frame, created, (0.0, 0.0, 0.0))
    apply_ball(frame, ball, config.BALL_CENTER, 0.0)
    apply_mouth(frame, created, 0.0)
    apply_eyes(frame, created, 1.0)
    for side in (-1, 1):
        apply_limb(frame, side, HUG_PALM[side], HUG_PALM_ROTATION, created)


def _ball_path(t: float) -> tuple[Vec3, float]:
    """The ball is pushed down, lands, bounces once and rolls off to the left."""
    start = config.BALL_CENTER
    if t < 0.28:
        drop = t / 0.28
        position = (
            start[0],
            start[1] - 0.10 * drop,
            start[2] + (config.BALL_RADIUS - start[2]) * (drop * drop),
        )
    elif t < 0.46:
        bounce = (t - 0.28) / 0.18
        position = (
            start[0],
            start[1] - 0.10 - 0.05 * bounce,
            config.BALL_RADIUS + 0.055 * math.sin(math.pi * bounce),
        )
    else:
        roll = (t - 0.46) / 0.54
        eased = 1.0 - (1.0 - roll) ** 2
        position = (
            start[0] - (start[0] - WISH_BALL[0]) * eased,
            start[1] - 0.15 + (WISH_BALL[1] - start[1] + 0.15) * roll,
            config.BALL_RADIUS,
        )
    # A ball rolling on the ground spins by the distance it travels over
    # its own radius.
    spin = (position[0] - start[0]) / config.BALL_RADIUS
    return position, spin


def build_motion(
    created: dict[str, bpy.types.Object],
    ball: bpy.types.Object,
    chime: bpy.types.Object,
) -> dict[str, tuple[int, int]]:
    """Key every clip and return the frame range of each one."""
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 620

    clips: dict[str, tuple[int, int]] = {}

    # --- hello: the ball is pushed down, bounces and rolls off ------------
    start, count = CLIP_RANGES["hello"]
    clips["hello"] = (start, count)
    for index in range(count):
        frame = start + index
        reset_pose(frame, created, ball)
        t = index / (count - 1)
        position, spin = _ball_path(t)
        apply_ball(frame, ball, position, spin)

        # The arms push the ball away and then the palms come up.
        push = min(1.0, t / 0.32)
        lift = max(0.0, (t - 0.30) / 0.70)
        for side in (-1, 1):
            palm = (
                HUG_PALM[side][0] + (WISH_PALM[side][0] - HUG_PALM[side][0]) * lift,
                HUG_PALM[side][1] - 0.05 * push
                + (WISH_PALM[side][1] - HUG_PALM[side][1] + 0.05 * push) * lift,
                HUG_PALM[side][2] + (WISH_PALM[side][2] - HUG_PALM[side][2]) * lift,
            )
            rotation = (
                HUG_PALM_ROTATION[0] + (WISH_PALM_ROTATION[0] - HUG_PALM_ROTATION[0]) * lift,
                0.0,
                0.0,
            )
            fingers = {}
            for index in range(3):
                digit = created[f"finger_{side}_{index}"]
                rest_offset, rest_rotation = digit["rest_offset"], digit["rest_rotation"]
                wish_offset, wish_rotation = WISH_FINGER_OFFSET[(side, index)]
                offset = tuple(a + (b - a) * lift for a, b in zip(rest_offset, wish_offset))
                finger_rotation = tuple(a + (b - a) * lift for a, b in zip(rest_rotation, wish_rotation))
                fingers[index] = (offset, finger_rotation)
            apply_limb(frame, side, palm, rotation, created, fingers)
        apply_mouth(frame, created, min(1.0, t / 0.35))
        apply_head(frame, created, (-0.03 * lift, 0.0, 0.0))

    # --- idle: a slow breath, largest at the last frame ------------------
    start, count = CLIP_RANGES["idle"]
    clips["idle"] = (start, count)
    for index in range(count):
        frame = start + index
        reset_pose(frame, created, ball)
        t = index / (count - 1)
        swell = 0.006 + 0.016 * t
        body = created["body"]
        body.scale = (1.0 + swell * 0.45, 1.0 + swell * 0.55, 1.0 - swell * 0.25)
        body.keyframe_insert("scale", frame=frame)
        for side in (-1, 1):
            palm = (
                HUG_PALM[side][0],
                HUG_PALM[side][1],
                HUG_PALM[side][2] + swell * 0.4,
            )
            apply_limb(frame, side, palm, HUG_PALM_ROTATION, created)
        apply_ball(
            frame,
            ball,
            (config.BALL_CENTER[0], config.BALL_CENTER[1], config.BALL_CENTER[2] + swell * 0.4),
        )

    # --- blink: half closed, then shut ------------------------------------
    start, count = CLIP_RANGES["blink"]
    clips["blink"] = (start, count)
    for index in range(count):
        frame = start + index
        reset_pose(frame, created, ball)
        apply_eyes(frame, created, 0.55 if index == 0 else 0.08)

    # --- nap: the head sinks down to sleep --------------------------------
    start, count = CLIP_RANGES["nap"]
    clips["nap"] = (start, count)
    for index in range(count):
        frame = start + index
        reset_pose(frame, created, ball)
        t = index / (count - 1)
        apply_head(frame, created, (0.115 * t, 0.0, 0.0))
        apply_mouth(frame, created, 0.25 * t)
        for side in (-1, 1):
            palm = (
                HUG_PALM[side][0],
                HUG_PALM[side][1],
                HUG_PALM[side][2] - 0.022 * t,
            )
            apply_limb(frame, side, palm, HUG_PALM_ROTATION, created)
        apply_ball(
            frame,
            ball,
            (config.BALL_CENTER[0], config.BALL_CENTER[1], config.BALL_CENTER[2] - 0.022 * t),
        )
    # The chime is at rest in every other state, and rotates about its real
    # ceiling pivot in the six response frames.
    start, count = CLIP_RANGES["chime"]
    clips["chime"] = (start, count)
    for frame in (1, start - 1, start + count):
        chime.rotation_euler = (0.0, 0.0, 0.0)
        chime.keyframe_insert("rotation_euler", frame=frame)
    for index, degrees in enumerate((7, 10, 6, -4, -6, -3)):
        frame = start + index
        reset_pose(frame, created, ball)
        chime.rotation_euler = (0.0, math.radians(degrees), 0.0)
        chime.keyframe_insert("rotation_euler", frame=frame)

    # A separate, reversible interaction: both paws knead the held ball
    # as its stripes turn.  The player's reverse pass returns it to rest.
    start, count = CLIP_RANGES["roll"]
    clips["roll"] = (start, count)
    for index in range(count):
        frame = start + index
        reset_pose(frame, created, ball)
        t = index / (count - 1)
        ease = 0.5 - 0.5 * math.cos(math.pi * t)
        lift = 0.018 * math.sin(math.pi * t)
        ball_position = (config.BALL_CENTER[0], config.BALL_CENTER[1], config.BALL_CENTER[2] + lift)
        apply_ball(frame, ball, ball_position, math.radians(70.0) * ease)
        apply_head(frame, created, (0.025 * ease, 0.0, 0.018 * ease))
        for side in (-1, 1):
            palm = HUG_PALM[side]
            offset = side * 0.012 * math.sin(math.pi * t)
            palm_position = (palm[0], palm[1] + offset, palm[2] + lift + offset)
            apply_limb(frame, side, palm_position, HUG_PALM_ROTATION, created)
    return clips
