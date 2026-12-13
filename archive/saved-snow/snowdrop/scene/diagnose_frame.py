"""Diagnostic: ray cast through the front view and report what is hit.

Used to identify unexpected shapes in the frame without guessing.
"""

import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from snowlib import config  # noqa: E402


def main() -> None:
    scene = bpy.context.scene
    camera = scene.camera
    scene.frame_set(config.FRAME_OFFSET + config.FRONT_INDEX)
    bpy.context.view_layer.update()
    origin = camera.matrix_world.translation

    print("ROW COLUMNS -> first hit object (fractions of the frame)", flush=True)
    corners = camera.data.view_frame(scene=scene)
    for index, corner in enumerate(corners):
        print(f"CORNER {index} {tuple(round(value, 4) for value in corner)}", flush=True)
    # Blender returns the frame as [top-right, bottom-right, bottom-left, top-left].
    top_right, bottom_right, bottom_left, top_left = corners[0], corners[1], corners[2], corners[3]
    rotation = camera.matrix_world.to_3x3()
    for row in range(0, 21):
        v = 1.0 - (row + 0.5) / 21.0
        row_hits = []
        for column in range(0, 40):
            u = (column + 0.5) / 40.0
            x = bottom_left.x + u * (bottom_right.x - bottom_left.x)
            y = bottom_left.y + v * (top_left.y - bottom_left.y)
            local = Vector((x, y, bottom_left.z))
            direction = (rotation @ local).normalized()
            hit, location, normal, index, obj, matrix = scene.ray_cast(
                bpy.context.evaluated_depsgraph_get(), origin, direction
            )
            if hit:
                row_hits.append(f"{obj.name.split()[0][:9]}")
            else:
                row_hits.append("sky")
        print(f"{row:2d} {' '.join(row_hits)}", flush=True)


if __name__ == "__main__":
    main()
