"""Validate the full production output against the scene that produced it."""
from __future__ import annotations

import hashlib
import json
import math
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLEND_TIME = (ROOT / "snow.blend").stat().st_mtime_ns
CLIPS = {"hello": 12, "idle": 4, "blink": 2, "nap": 3, "chime": 6, "roll": 8}


def check_png(path: Path, expected_size: tuple[int, int]) -> str:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    assert path.stat().st_mtime_ns >= BLEND_TIME, f"older than blend: {path}"
    pos = 8
    compressed = bytearray()
    found_end = False
    size = None
    while pos < len(data):
        length = struct.unpack_from(">I", data, pos)[0]
        kind = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        crc = struct.unpack_from(">I", data, pos + 8 + length)[0]
        assert zlib.crc32(kind + chunk) == crc, f"bad PNG chunk: {path}"
        if kind == b"IHDR":
            size = struct.unpack_from(">II", chunk)
        elif kind == b"IDAT":
            compressed.extend(chunk)
        elif kind == b"IEND":
            found_end = True
            break
        pos += 12 + length
    assert found_end and size == expected_size, (path, size, expected_size)
    assert len(zlib.decompress(compressed)) > expected_size[0] * expected_size[1], path
    return hashlib.sha256(data).hexdigest()


expected = [(ROOT / "frames" / f"{index:02d}.png", (1200, 900)) for index in range(25)]
expected += [(ROOT / f"{name}.png", (1200, 900)) for name in ("preview", "sleep", "wish")]
expected.append((ROOT / "still.png", (1920, 1440)))
for clip, count in CLIPS.items():
    directory = ROOT / "motion" / clip
    actual = sorted(path.name for path in directory.glob("*.png"))
    assert actual == [f"{index:02d}.png" for index in range(count)], (clip, actual)
    expected.extend((directory / f"{index:02d}.png", (960, 720)) for index in range(count))

hashes = {str(path.relative_to(ROOT)): check_png(path, size) for path, size in expected}
assert len({hashes[f"frames/{index:02d}.png"] for index in range(25)}) == 25
for clip, count in CLIPS.items():
    assert len({hashes[f"motion/{clip}/{index:02d}.png"] for index in range(count)}) == count, clip
projection_path = ROOT / "projections.json"
assert projection_path.stat().st_mtime_ns >= BLEND_TIME
projections = json.loads(projection_path.read_text())
assert set(projections) == {*(f"{index:02d}" for index in range(25)), "sleep", "wish"}
assert all(len(point) == 2 and all(math.isfinite(x) and 0 <= x <= 1 for x in point) for point in projections.values())
print(f"VERIFIED {len(expected)} PNG files, CRC, decompression, dimensions, freshness and uniqueness; {len(projections)} projections")
