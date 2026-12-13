"""Poses for the squirrel.

The head tilts, and the body has to follow or the neck tears open.  The
browser cannot read an armature, so the same maths lives in the shader
there: a weighted rotation about the head pivot, blended from the base
positions to the rotated ones by a weight that ramps up the neck.

Blender gets the same answer as a shape key, computed with the same
formula, so the picture and the interactive build agree.
"""

from __future__ import annotations

import math
from typing import Sequence

import bpy
import numpy as np
from mathutils import Matrix, Vector

from . import character, config, geom

Vec3 = tuple[float, float, float]

HEAD_PARTS = (
    "ear_{side}",
    "inner_ear_{side}",
    "eye_{side}",
    "pupil_{side}",
    "lid_{side}",
    "whisker_{side}_{index}",
    "curl",
)


def tilt_matrix(angle: float, pitch: float) -> Matrix:
    """The head's rotation about its pivot.

    The yaw turns the crown towards the ball and the pitch dips the muzzle
    down towards it, which is what makes the head read as leaning over the
    thing it is guarding.
    """
    rotation = (
        Matrix.Translation(Vector(config.HEAD_PIVOT))
        @ Matrix.Rotation(pitch, 4, "X")
        @ Matrix.Rotation(angle, 4, "Y")
        @ Matrix.Translation(-Vector(config.HEAD_PIVOT))
    )
    return rotation


def neck_weight(z: float) -> float:
    """How much of the head rotation a vertex at this height takes."""
    low = config.NECK_BLEND_LOW
    high = config.NECK_BLEND_HIGH
    if high <= low:
        return 1.0 if z >= high else 0.0
    t = min(1.0, max(0.0, (z - low) / (high - low)))
    return t * t * (3.0 - 2.0 * t)


def deform_positions(
    coords: np.ndarray,
    rotation: Matrix,
    pivot: Sequence[float] = config.HEAD_PIVOT,
) -> np.ndarray:
    """Blend every vertex between its base position and its rotated one.

    The rotation is applied to the offset from the pivot, and the pivot is
    added back once at the end; adding it inside the rotation as well would
    shift the whole head twice over.
    """
    pivot_array = np.asarray(pivot, dtype=np.float64)
    weights = np.array([neck_weight(float(z)) for z in coords[:, 2]], dtype=np.float64)
    relative = coords - pivot_array
    matrix = np.array(rotation, dtype=np.float64)
    rotated = relative @ matrix[:3, :3].T
    weights = weights[:, None]
    return pivot_array + relative * (1.0 - weights) + rotated * weights


def add_tilt_shape_key(
    obj: bpy.types.Object,
    rotation: Matrix,
    name: str = "Tilt",
) -> bpy.types.Object:
    """Store the tilted pose of a mesh as a shape key."""
    if obj.type != "MESH":
        raise TypeError(f"cannot add a shape key to {obj.type}")
    mesh = obj.data
    coords = np.empty(len(mesh.vertices) * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", coords)
    coords = coords.reshape(-1, 3)
    deformed = deform_positions(coords, rotation)
    obj.shape_key_add(name="Basis")
    key = obj.shape_key_add(name=name)
    key.data.foreach_set("co", deformed.astype(np.float32).ravel())
    mesh.update()
    return key


def transform_curve_positions(obj: bpy.types.Object, rotation: Matrix) -> None:
    """Move every control point of a coat into the tilted pose.

    Curves have no shape keys, so the tilted coat is a second copy of the
    strands with their points rotated, and the two copies take turns being
    visible.  The same weighted rotation is used as for the mesh, so the
    strands stay on the surface they grew from.
    """
    positions = obj.data.attributes["position"]
    # The attribute is 32 bit, so the buffer has to be 32 bit as well or
    # Blender refuses the read with an overflow.
    coords = np.empty(len(positions.data) * 3, dtype=np.float32)
    positions.data.foreach_get("vector", coords)
    coords = coords.reshape(-1, 3).astype(np.float64)
    deformed = deform_positions(coords, rotation)
    positions.data.foreach_set(
        "vector", np.ascontiguousarray(deformed, dtype=np.float32).ravel()
    )


def duplicate_curve_tilted(obj: bpy.types.Object, rotation: Matrix) -> bpy.types.Object:
    """A copy of a coat, already moved into the tilted pose."""
    data = obj.data.copy()
    copy = bpy.data.objects.new(f"{obj.name} tilted", data)
    geom.link(copy)
    copy.location = obj.location.copy()
    copy.rotation_euler = obj.rotation_euler.copy()
    copy.scale = obj.scale.copy()
    transform_curve_positions(copy, rotation)
    if obj.parent is not None:
        copy.parent = obj.parent
        copy.matrix_parent_inverse = obj.matrix_parent_inverse.copy()
    return copy


def key_visibility(
    obj: bpy.types.Object,
    frames: Sequence[tuple[int, bool]],
) -> None:
    """Show an object on some frames and hide it on others."""
    for frame, hidden in frames:
        obj.hide_render = hidden
        obj.hide_viewport = hidden
        obj.keyframe_insert("hide_render", frame=frame)
        obj.keyframe_insert("hide_viewport", frame=frame)
    geom.set_constant_interpolation(obj, "hide_render")
    geom.set_constant_interpolation(obj, "hide_viewport")


def key_shape_key(key: bpy.types.ShapeKey, frames: Sequence[tuple[int, float]]) -> None:
    """Key a shape key's value at the given frames."""
    for frame, value in frames:
        key.value = value
        key.keyframe_insert("value", frame=frame)


def head_parts(created: dict[str, object]) -> list[bpy.types.Object]:
    """The objects that ride on the head."""
    parts: list[bpy.types.Object] = []
    for side in (-1, 1):
        for template in ("ear", "inner_ear", "eye", "pupil", "lid", "glint"):
            name = f"{template}_{side}"
            if name in created:
                parts.append(created[name])
        for index in range(3):
            name = f"whisker_{side}_{index}"
            if name in created:
                parts.append(created[name])
    if "curl" in created:
        parts.append(created["curl"])
    return parts


def build_head_rig(created: dict[str, object]) -> bpy.types.Object:
    """An empty that carries every head part, so the tilt is one rotation."""
    rig = bpy.data.objects.new("head rig", None)
    bpy.context.scene.collection.objects.link(rig)
    rig.location = config.HEAD_PIVOT
    rig.empty_display_size = 0.12
    # The rig has to have a real world matrix before anything is parented
    # to it, or the parent inverse would be computed against nothing.
    bpy.context.view_layer.update()
    for part in head_parts(created):
        geom.parent_keep_world(part, rig)
    return rig


def place_limbs(
    created: dict[str, object],
    ball_center: Sequence[float],
    ball_radius: float,
    mode: str = "neutral",
) -> None:
    """Put both arms and both paws on the ball at its current place."""
    placer = character.tilt_limb_pose if mode == "tilt" else character.limb_pose
    for side in (-1, 1):
        pose = placer(side, ball_center, ball_radius)
        palm_position: Vector = pose["palm"]
        shoulder = Vector(config.SHOULDER[side])
        character.place_arm(
            created[f"arm_{side}"],
            tuple(shoulder),
            palm_position,
            config.ARM_REST_LENGTH,
        )
        created[f"paw_{side}"].location = palm_position
        for index, finger in enumerate(pose["fingers"]):
            digit = created[f"finger_{side}_{index}"]
            digit.location = finger["position"]
            normal = finger["normal"]
            tangent = finger["tangent"]
            side_axis = normal.cross(tangent).normalized()
            digit.rotation_euler = Matrix(
                (
                    (tangent.x, side_axis.x, normal.x),
                    (tangent.y, side_axis.y, normal.y),
                    (tangent.z, side_axis.z, normal.z),
                )
            ).to_euler("XYZ")


def key_pose(
    created: dict[str, object],
    head_rig: bpy.types.Object,
    ball: bpy.types.Object,
    frame: int,
    mode: str,
) -> None:
    """Write one whole pose.

    Every pose writes the arms, the ball and the head, so a pose never
    inherits a half of the pose before it.
    """
    if mode == "tilt":
        rotation = tilt_matrix(config.HEAD_TILT_ANGLE, config.HEAD_TILT_PITCH)
        ball_center = config.BALL_TILT_CENTER
        ball_rotation = (0.0, 0.0, -0.22)
    else:
        rotation = tilt_matrix(0.0, 0.0)
        ball_center = config.BALL_CENTER
        ball_rotation = (0.0, 0.0, 0.0)

    head_rig.rotation_euler = rotation.to_euler("XYZ")
    head_rig.keyframe_insert("rotation_euler", frame=frame)

    place_limbs(created, ball_center, config.BALL_RADIUS, mode)
    for side in (-1, 1):
        for name in (f"arm_{side}", f"paw_{side}"):
            created[name].keyframe_insert("location", frame=frame)
            created[name].keyframe_insert("rotation_euler", frame=frame)
            created[name].keyframe_insert("scale", frame=frame)
        for index in range(3):
            digit = created[f"finger_{side}_{index}"]
            digit.keyframe_insert("location", frame=frame)
            digit.keyframe_insert("rotation_euler", frame=frame)

    ball.location = ball_center
    ball.rotation_euler = ball_rotation
    ball.keyframe_insert("location", frame=frame)
    ball.keyframe_insert("rotation_euler", frame=frame)
