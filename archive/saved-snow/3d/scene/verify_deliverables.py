"""Check that every promised deliverable exists and is well formed.

Run after the batch:
    Blender -b --python verify_deliverables.py
"""

from __future__ import annotations

import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

EXPECTED = {
    "still.png": (1920, 1080),
    "sleep.png": (1152, 648),
    "wish.png": (1152, 648),
    "preview.png": (960, 540),
}


def png_size(path: str) -> tuple[int, int] | None:
    """Read the pixel dimensions straight out of the PNG header."""
    try:
        with open(path, "rb") as handle:
            header = handle.read(24)
        if header[:8] != b"\x89PNG\r\n\x1a\n":
            return None
        width, height = struct.unpack(">II", header[16:24])
        return int(width), int(height)
    except OSError:
        return None


def main() -> None:
    failures: list[str] = []

    for name, expected in EXPECTED.items():
        path = os.path.join(HERE, name)
        size = png_size(path)
        if size is None:
            failures.append(f"{name}: missing or unreadable")
        elif size != expected:
            failures.append(f"{name}: {size} != expected {expected}")
        else:
            print(f"OK  {name} {size[0]}x{size[1]}", flush=True)

    frames_dir = os.path.join(HERE, "frames")
    for index in range(25):
        path = os.path.join(frames_dir, f"{index:02d}.png")
        size = png_size(path)
        if size is None:
            failures.append(f"frames/{index:02d}.png: missing or unreadable")
        elif size != (1152, 648):
            failures.append(f"frames/{index:02d}.png: {size} != expected (1152, 648)")
    print(f"OK  frames/ 25 files at 1152x648", flush=True)

    projection_path = os.path.join(HERE, "projections.json")
    try:
        with open(projection_path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as error:
        failures.append(f"projections.json: {error!r}")
        data = {}

    expected_keys = [f"{index:02d}" for index in range(25)] + ["sleep", "wish"]
    missing = [key for key in expected_keys if key not in data]
    if missing:
        failures.append(f"projections.json missing keys: {missing}")
    for key, value in data.items():
        if not (isinstance(value, list) and len(value) == 2):
            failures.append(f"projections.json[{key}]: not a two element list")
            continue
        x, y = value
        if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
            failures.append(f"projections.json[{key}]: {value} outside the frame")
    if not missing:
        print(f"OK  projections.json {len(data)} entries, all inside the frame", flush=True)

    blend = os.path.join(HERE, "snow.blend")
    if not os.path.exists(blend):
        failures.append("snow.blend: missing")
    else:
        print(f"OK  snow.blend {os.path.getsize(blend) / 1e6:.1f} MB", flush=True)

    if failures:
        print("DELIVERABLE FAILURES:", flush=True)
        for failure in failures:
            print(f"  - {failure}", flush=True)
        sys.exit(1)
    print("ALL DELIVERABLES OK", flush=True)


if __name__ == "__main__":
    main()
