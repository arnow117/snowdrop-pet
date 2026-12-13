"""Verify that nothing important is cropped across the parallax arc.

For every delivered frame this projects the world bounding box of the
character, the ball and the tree into normalised image space and reports
whether any of them leaves the frame.
"""

from __future__ import annotations

import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from snowlib import config, geom  # noqa: E402

TRACKED = {
    "head": "hamster head",
    "body": "hamster body",
    "ball": "rainbow ball",
    "tree": "tree needles",
    "lamp": "lamp shade",
}


def bounds(obj: bpy.types.Object) -> list[Vector]:
    """Real surface points, not the bounding box corners.

    The bounding box of a lopsided object reaches further out than the
    object itself, which reports cropping that is not actually there.
    """
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        count = len(mesh.vertices)
        if count == 0:
            return [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
        step = max(1, count // 900)
        matrix = obj.matrix_world
        return [
            matrix @ mesh.vertices[index].co
            for index in range(0, count, step)
        ]
    finally:
        evaluated.to_mesh_clear()


def main() -> None:
    scene = bpy.context.scene
    camera = scene.camera
    objects = {key: bpy.data.objects[name] for key, name in TRACKED.items() if name in bpy.data.objects}
    problems = 0

    frames = [config.FRAME_OFFSET + index for index in range(config.FRAME_COUNT)]
    frames += [config.SLEEP_FRAME, config.WISH_FRAME]
    for frame in frames:
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        line = []
        for key, obj in objects.items():
            projected = [world_to_camera_view(scene, camera, corner) for corner in bounds(obj)]
            u_min = min(p.x for p in projected)
            u_max = max(p.x for p in projected)
            v_min = min(p.y for p in projected)
            v_max = max(p.y for p in projected)
            cropped = u_min < 0.0 or u_max > 1.0 or v_min < 0.0 or v_max > 1.0
            problems += int(cropped)
            line.append(f"{key}[{u_min:.2f}-{u_max:.2f},{1 - v_max:.2f}-{1 - v_min:.2f}]{'!' if cropped else ''}")
        print(f"frame {frame:2d} " + "  ".join(line), flush=True)

    print(f"CROPPED_PROBLEMS {problems}", flush=True)


if __name__ == "__main__":
    main()
