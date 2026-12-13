"""Render a few actual timeline frames for local motion inspection."""
import os
import sys
from pathlib import Path

import bpy

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import render

render.enable_gpu(bpy.context.scene)
render.configure(samples=8, resolution=(480, 360), threshold=0.05)
directory = root / "tools" / "motion_checks"
directory.mkdir(exist_ok=True)
for label, frame in (
    ("hello_start", 100), ("hello_middle", 105), ("hello_end", 111),
    ("chime_start", 500), ("chime_peak", 501), ("chime_end", 505),
    ("roll_start", 600), ("roll_middle", 603), ("roll_end", 607),
):
    render.render_to(os.fspath(directory / f"{label}.png"), frame)
