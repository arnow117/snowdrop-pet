"""Render the embrace scene.

Run with:
    Blender -b -t 6 --python-exit-code 1 snow.blend --python render.py -- preview
    Blender -b -t 6 --python-exit-code 1 snow.blend --python render.py -- stills

``preview`` is a small, cheap look at the picture; ``stills`` renders the
two delivered frames at the delivery size.  Nothing here renders a long
sequence: each frame is a still, and the samples are counted.
"""

from __future__ import annotations

import os
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from snowlib import config, stage  # noqa: E402

OUTPUT_DIR = os.path.join(config.GENERATED_DIR, "renders")


def configure(samples: int, resolution: int, threshold: float) -> None:
    scene = bpy.context.scene
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = threshold
    scene.render.resolution_x = resolution
    scene.render.resolution_y = resolution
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


def main() -> None:
    arguments = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    mode = arguments[0] if arguments else "preview"
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    stage.enable_gpu(bpy.context.scene)
    started = time.time()

    if mode == "preview":
        configure(config.SAMPLES_PREVIEW, config.PREVIEW_SIZE, 0.03)
        render_to(os.path.join(OUTPUT_DIR, "preview-neutral.png"), config.FRAME_NEUTRAL)
        render_to(os.path.join(OUTPUT_DIR, "preview-tilt.png"), config.FRAME_TILT)
    elif mode == "stills":
        configure(config.SAMPLES_FINAL, config.RENDER_SIZE, 0.012)
        render_to(os.path.join(OUTPUT_DIR, "01-neutral-hold.png"), config.FRAME_NEUTRAL)
        render_to(os.path.join(OUTPUT_DIR, "02-tilt-guard.png"), config.FRAME_TILT)
    elif mode == "both":
        configure(config.SAMPLES_PREVIEW, config.PREVIEW_SIZE, 0.03)
        render_to(os.path.join(OUTPUT_DIR, "preview-neutral.png"), config.FRAME_NEUTRAL)
        render_to(os.path.join(OUTPUT_DIR, "preview-tilt.png"), config.FRAME_TILT)
        configure(config.SAMPLES_FINAL, config.RENDER_SIZE, 0.012)
        render_to(os.path.join(OUTPUT_DIR, "01-neutral-hold.png"), config.FRAME_NEUTRAL)
        render_to(os.path.join(OUTPUT_DIR, "02-tilt-guard.png"), config.FRAME_TILT)
    else:
        raise SystemExit(f"unknown mode: {mode}")
    print("TOTAL_SECONDS", round(time.time() - started, 1), flush=True)


if __name__ == "__main__":
    main()
