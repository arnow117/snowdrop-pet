"""Render the snow diorama.

Run with:
    Blender -b snow.blend --python render.py -- preview
    Blender -b snow.blend --python render.py -- still
    Blender -b snow.blend --python render.py -- frames
    Blender -b snow.blend --python render.py -- states
    Blender -b snow.blend --python render.py -- projections
    Blender -b snow.blend --python render.py -- all
    Blender -b snow.blend --python render.py -- production
"""

from __future__ import annotations

import json
import os
import sys
import time

import bpy
from bpy_extras.object_utils import world_to_camera_view

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from snowlib import config, geom, motion  # noqa: E402


def enable_gpu(scene: bpy.types.Scene) -> str:
    """Prefer the Metal GPU, falling back to CPU when it is unavailable."""
    try:
        preferences = bpy.context.preferences.addons["cycles"].preferences
        preferences.compute_device_type = "METAL"
        try:
            preferences.refresh_devices()
        except AttributeError:
            preferences.get_devices()
        for device in preferences.devices:
            device.use = device.type == "METAL"
        if any(device.use for device in preferences.devices):
            scene.cycles.device = "GPU"
        else:
            scene.cycles.device = "CPU"
    except Exception as error:  # noqa: BLE001
        print("GPU setup failed:", repr(error), flush=True)
        scene.cycles.device = "CPU"
    print("RENDER DEVICE", scene.cycles.device, flush=True)
    return scene.cycles.device


def configure(samples: int, resolution: tuple[int, int], threshold: float) -> None:
    scene = bpy.context.scene
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = threshold
    scene.render.resolution_x = resolution[0]
    scene.render.resolution_y = resolution[1]
    scene.render.resolution_percentage = 100
    scene.render.use_file_extension = False
    scene.render.image_settings.file_format = "PNG"


def render_to(path: str, frame: int) -> float:
    scene = bpy.context.scene
    scene.frame_set(frame)
    scene.render.filepath = path
    started = time.time()
    bpy.ops.render.render(write_still=True)
    elapsed = time.time() - started
    print(f"RENDERED {path} frame={frame} seconds={elapsed:.1f}", flush=True)
    return elapsed


def render_preview() -> None:
    configure(samples=28, resolution=config.PREVIEW_SIZE, threshold=0.03)
    render_to(os.path.join(HERE, "preview.png"), config.FRAME_OFFSET + config.FRONT_INDEX)


def render_still() -> None:
    configure(samples=64, resolution=config.STILL_SIZE, threshold=0.012)
    render_to(os.path.join(HERE, "still.png"), config.FRAME_OFFSET + config.FRONT_INDEX)


def render_frames() -> None:
    directory = os.path.join(HERE, "frames")
    os.makedirs(directory, exist_ok=True)
    configure(samples=24, resolution=config.FRAME_SIZE, threshold=0.025)
    started = time.time()
    for index in range(config.FRAME_COUNT):
        path = os.path.join(directory, f"{index:02d}.png")
        render_to(path, config.FRAME_OFFSET + index)
    print(f"FRAMES TOTAL seconds={time.time() - started:.1f}", flush=True)


def render_states() -> None:
    configure(samples=40, resolution=config.FRAME_SIZE, threshold=0.018)
    render_to(os.path.join(HERE, "sleep.png"), config.SLEEP_FRAME)
    render_to(os.path.join(HERE, "wish.png"), config.WISH_FRAME)


def write_projections() -> None:
    """Ball centre in normalised image space for every delivered frame."""
    scene = bpy.context.scene
    camera = scene.camera
    ball = bpy.data.objects["rainbow ball"]
    scene.frame_set(config.FRAME_OFFSET + config.FRONT_INDEX)
    bpy.context.view_layer.update()

    data: dict[str, list[float]] = {}
    for index in range(config.FRAME_COUNT):
        scene.frame_set(config.FRAME_OFFSET + index)
        bpy.context.view_layer.update()
        position = geom.world_matrix(ball).translation
        projected = world_to_camera_view(scene, camera, position)
        data[f"{index:02d}"] = [round(projected.x, 5), round(1.0 - projected.y, 5)]

    for key, frame in (("sleep", config.SLEEP_FRAME), ("wish", config.WISH_FRAME)):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        position = geom.world_matrix(ball).translation
        projected = world_to_camera_view(scene, camera, position)
        data[key] = [round(projected.x, 5), round(1.0 - projected.y, 5)]

    path = os.path.join(HERE, "projections.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, sort_keys=True)
    print(f"PROJECTIONS {len(data)} entries -> {path}", flush=True)


def render_candidates() -> None:
    """The five images a review round needs, without the full sweep."""
    directory = os.path.join(HERE, "frames")
    os.makedirs(directory, exist_ok=True)
    configure(samples=16, resolution=(960, 720), threshold=0.03)
    render_to(os.path.join(HERE, "preview.png"), config.FRAME_OFFSET + config.FRONT_INDEX)
    render_to(os.path.join(directory, "00.png"), config.FRAME_OFFSET)
    render_to(os.path.join(directory, "24.png"), config.FRAME_OFFSET + config.FRAME_COUNT - 1)
    render_to(os.path.join(HERE, "sleep.png"), config.SLEEP_FRAME)
    render_to(os.path.join(HERE, "wish.png"), config.WISH_FRAME)


def render_motion() -> None:
    """Render the real keyed motion clips for the player."""
    configure(samples=18, resolution=(960, 720), threshold=0.03)
    for name, (start, count) in motion.CLIP_RANGES.items():
        directory = os.path.join(HERE, "motion", name)
        os.makedirs(directory, exist_ok=True)
        for index in range(count):
            render_to(os.path.join(directory, f"{index:02d}.png"), start + index)


def main() -> None:
    arguments = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    mode = arguments[0] if arguments else "preview"
    device = enable_gpu(bpy.context.scene)
    if mode == "production" and device != "GPU":
        raise RuntimeError("Production requires the Metal GPU")
    started = time.time()
    if mode == "preview":
        render_preview()
    elif mode == "still":
        render_still()
    elif mode == "frames":
        render_frames()
    elif mode == "states":
        render_states()
    elif mode == "candidates":
        render_candidates()
    elif mode == "motion":
        render_motion()
    elif mode == "projections":
        write_projections()
    elif mode == "all":
        render_preview()
        render_states()
        render_frames()
        render_still()
        write_projections()
    elif mode == "production":
        write_projections()
        render_frames()
        render_states()
        render_motion()
        render_still()
        render_preview()
    else:
        raise SystemExit(f"unknown mode: {mode}")
    print(f"TOTAL_SECONDS {time.time() - started:.1f}", flush=True)


if __name__ == "__main__":
    main()
