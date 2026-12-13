"""Render both ends of the camera arc before committing to the full sweep."""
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
for label, frame in (("edge_left", 1), ("edge_right", 25)):
    render.render_to(os.fspath(directory / f"{label}.png"), frame)
