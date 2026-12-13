"""Build the self contained snowdrop scene into snow.blend.

Run with:
    Blender -b -t 6 --python build_scene.py
"""

from __future__ import annotations

import os
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from snowlib import character, config, diorama, geom, motion, room, stage  # noqa: E402


def main() -> None:
    started = time.time()
    geom.reset_scene()

    materials = diorama.set_materials()
    materials.update(character.character_materials())

    room_objects = room.build_room()
    created = character.build(materials)
    ball = stage.build_ball(materials)
    stage.build_camera()
    stage.build_lights()
    stage.setup_world()
    stage.setup_render(samples=32, resolution=config.FRAME_SIZE, threshold=0.016)

    stage.animate_states(created, ball, materials["rainbow_strength"])
    motion.build_motion(created, ball, room_objects["chime"])

    bpy.context.scene.frame_set(config.FRAME_OFFSET + config.FRONT_INDEX)
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "snow.blend"))

    strands = sum(
        len(obj.data.points) // config.FUR_SEGMENTS
        for obj in bpy.data.objects
        if obj.type == "CURVES"
    )
    print(
        f"BUILD COMPLETE objects={len(bpy.data.objects)} strands={strands} "
        f"seconds={time.time() - started:.1f}",
        flush=True,
    )


if __name__ == "__main__":
    main()
