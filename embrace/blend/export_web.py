"""Write the browser's copy of the scene.

Run with:
    Blender -b -t 6 --python-exit-code 1 snow.blend --python export_web.py

It reads the .blend that build_scene.py made, turns the curve parts into
meshes, grows a thin ribbon coat for the browser, and writes a binary of
meshes plus a JSON manifest of nodes and constants into web/assets.
"""

from __future__ import annotations

import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from snowlib import camera as camera_math  # noqa: E402
from snowlib import config, webexport  # noqa: E402


def normalise(name: str) -> str:
    """The short key an object is known by.

    Blender calls the parts "squirrel inner ear -1" and the browser wants
    "inner_ear_-1", so the names are translated once, here.
    """
    if not name.startswith("squirrel "):
        return name
    parts = name[len("squirrel ") :].split(" ")
    if parts[0] == "body":
        return "body"
    if parts == ["heart", "curl"]:
        return "curl"
    if parts[0] == "curl":
        return "curl"
    if parts[0] == "inner" and len(parts) > 2 and parts[1] == "ear":
        return f"inner_ear_{parts[2]}"
    key = parts[0]
    side = parts[1] if len(parts) > 1 else ""
    index = parts[2] if len(parts) > 2 else ""
    return f"{key}_{side}" + (f"_{index}" if index else "")


def main() -> None:
    scene = bpy.context.scene
    scene.frame_set(config.FRAME_NEUTRAL)
    bpy.context.view_layer.update()

    # The curve based parts have to become meshes before they can travel.
    webexport.convert_curves([obj for obj in bpy.data.objects if obj.type == "CURVE"])
    bpy.context.view_layer.update()

    created: dict[str, bpy.types.Object] = {}
    for obj in bpy.data.objects:
        # Only meshes travel; the coats are curves and the browser grows
        # its own thin one from the body.
        if obj.type != "MESH":
            continue
        key = normalise(obj.name)
        if key in created:
            print(f"DUPLICATE KEY {key} from {obj.name}", flush=True)
            continue
        created[key] = obj
    print("EXPORT KEYS", sorted(created), flush=True)

    if "body" not in created:
        raise SystemExit("the scene has no squirrel body; build it first")

    plate_camera = camera_math.PlateCamera(
        config.CAMERA_POSITION,
        config.CAMERA_LOOK_AT,
        config.CAMERA_LENS,
        config.CAMERA_SENSOR,
        config.RENDER_SIZE,
    )

    manifest = webexport.export(
        plate_camera=plate_camera,
        created=created,
        ball=created.get("rainbow ball") or bpy.data.objects["rainbow ball"],
        atlas_path=os.path.join(config.GENERATED_DIR, "atlas.png"),
        ball_texture_path=os.path.join(config.GENERATED_DIR, "ball_stripes.png"),
        room_path=config.PLATE_ROOM,
    )
    print("EXPORTED", len(manifest["nodes"]), "nodes", flush=True)


if __name__ == "__main__":
    main()
