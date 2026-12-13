"""Build the self contained snow diorama into snow.blend.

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

from snowlib import character, config, diorama, geom, stage  # noqa: E402


def main() -> None:
    started = time.time()
    geom.reset_scene()

    materials = diorama.set_materials()
    materials.update(character.character_materials())

    diorama.build_sill(materials)
    diorama.build_tree(materials)
    lamp = diorama.build_lamp(materials)
    diorama.build_mug(materials)
    diorama.build_background(materials)

    created = character.build(materials)
    ball, ball_glow = stage.build_ball(materials)
    stage.build_camera()
    lights = stage.build_lights(lamp["bulb_position"], config.TREE_POS)
    stage.setup_world()
    stage.setup_render(samples=48, resolution=config.FRAME_SIZE, threshold=0.015)

    stage.animate_states(
        created,
        ball,
        ball_glow,
        materials["rainbow_strength"],
        materials["bulb_strength"],
        [lights["tree_0"], lights["tree_1"], lights["tree_2"]],
    )

    bpy.context.scene.frame_set(config.SLEEP_FRAME + 1)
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
