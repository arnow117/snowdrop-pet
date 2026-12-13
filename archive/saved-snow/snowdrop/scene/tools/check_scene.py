"""Check pose isolation, limb connectivity, and key scene geometry."""
import math
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from snowlib import config, motion

scene = bpy.context.scene
arm_names = [f"hamster arm {side}" for side in (-1, 1)]
for frame in [1, 13, 25, 30, 31, *range(100, 112), 200, 203, 300, 301, 400, 402, *range(500, 506), *range(600, 608)]:
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    for side, arm_name in zip((-1, 1), arm_names):
        arm = bpy.data.objects[arm_name]
        palm = bpy.data.objects[f"hamster hand {side}"]
        tip_length = max(vertex.co.z for vertex in arm.data.vertices)
        tip = arm.matrix_world @ Vector((0, 0, tip_length))
        distance = (tip - palm.matrix_world.translation).length
        assert distance < 0.10, (frame, side, distance)
        assert bpy.data.objects[f"hamster palm pad {side}"].parent == palm
    ball = bpy.data.objects["rainbow ball"]
    assert ball.matrix_world.translation.z >= config.BALL_RADIUS - 1e-5, (frame, ball.location[:])
    chime = bpy.data.objects["room_chime_pivot"]
    expected = (7, 10, 6, -4, -6, -3)[frame - 500] if 500 <= frame <= 505 else 0
    assert abs(math.degrees(chime.rotation_euler.y) - expected) < 1e-4, (frame, chime.rotation_euler[:])
    if frame in (1, 13, 25, 31, 100, 500, 600):
        assert not bpy.data.objects["hamster eye -1"].hide_render, frame
        assert abs(bpy.data.objects["hamster eye -1"].scale.z - 1.0) < 1e-5, frame
scene.frame_set(111)
ball = bpy.data.objects["rainbow ball"]
end_position = ball.location.copy()
end_rotation = ball.rotation_euler.y
scene.frame_set(31)
assert (ball.location - end_position).length < 1e-5
assert abs(ball.rotation_euler.y - end_rotation) < 1e-5
scene.frame_set(607)
assert abs(math.degrees(ball.rotation_euler.y) - 70) < 1e-3
for side in (-1, 1):
    foot = bpy.data.objects[f"hamster foot {side}"]
    low = min((foot.matrix_world @ vertex.co).z for vertex in foot.data.vertices)
    assert -0.015 < low < 0.025, (side, low)
for obj in bpy.data.objects:
    if obj.type == "CURVES":
        coords = np.empty(len(obj.data.points) * 3, dtype=np.float32)
        obj.data.points.foreach_get("position", coords)
        assert np.isfinite(coords).all(), obj.name
print("CHECK PASSED: limb tips, palm parenting, grounded ball and feet, chime isolation, pose continuity, roll and finite hair")

with (Path(__file__).resolve().parents[1] / "projections.json").open(encoding="utf-8") as handle:
    projections = json.load(handle)
for index in range(25):
    scene.frame_set(index + 1)
    bpy.context.view_layer.update()
    position = ball.matrix_world.translation
    point = world_to_camera_view(scene, scene.camera, position)
    expected = projections[f"{index:02d}"]
    assert abs(point.x - expected[0]) < 1e-5 and abs(1.0 - point.y - expected[1]) < 1e-5
for name, frame in (("sleep", 30), ("wish", 31)):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    point = world_to_camera_view(scene, scene.camera, ball.matrix_world.translation)
    expected = projections[name]
    assert abs(point.x - expected[0]) < 1e-5 and abs(1.0 - point.y - expected[1]) < 1e-5
print("CHECK PASSED: all 27 ball projections match evaluated scene geometry")
