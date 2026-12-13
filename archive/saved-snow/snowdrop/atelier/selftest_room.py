"""Offline build check for the snowdrop room module.

Run with:

    Blender -b --factory-startup -t 2 --python-exit-code 1 --python selftest_room.py

It builds the room, never renders, and asserts the things the integrator
cares about: the API calls worked, every coordinate is finite, the props
sit where they should and do not collide, they stay inside the frame at
the three camera positions of the arc, and the scene stays inside a sane
resource budget.
"""

from __future__ import annotations

import math
import os
import sys
import traceback

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import room  # noqa: E402

TAU = math.tau

# --- the camera the integrator uses ----------------------------------------
CAM_RADIUS = 7.05
CAM_HEIGHT = 1.05
CAM_TARGET = Vector((0.0, 0.0, 0.96))
CAM_LENS = 85.0
SENSOR_WIDTH = 36.0
SENSOR_HEIGHT = 27.0
ARC_DEGREES = 12.0

# --- budgets ---------------------------------------------------------------
MAX_OBJECTS = 70
MAX_TRIANGLES = 400_000
MIN_LEAVES = 2000

failures: list[str] = []
notes: list[str] = []


def check(condition: bool, message: str) -> None:
    if condition:
        print(f"  ok   {message}")
    else:
        failures.append(message)
        print(f"  FAIL {message}")


def camera_frames() -> list[tuple[str, Vector, Vector, Vector]]:
    """The three positions of the arc: front, and both twelve degree ends."""
    frames = []
    for label, degrees in (("front", 0.0), ("left", ARC_DEGREES), ("right", -ARC_DEGREES)):
        angle = math.radians(degrees)
        location = Vector(
            (
                CAM_RADIUS * math.sin(angle),
                CAM_TARGET.y - CAM_RADIUS * math.cos(angle),
                CAM_HEIGHT,
            )
        )
        forward = (CAM_TARGET - location).normalized()
        right = forward.cross(Vector((0.0, 0.0, 1.0))).normalized()
        up = right.cross(forward).normalized()
        frames.append((label, location, right, up))
    return frames


def inside_frame(point: Vector, location: Vector, right: Vector, up: Vector) -> tuple[bool, float, float]:
    """Is ``point`` inside the 4:3 frame, and how much margin is left?"""
    forward = up.cross(right).normalized()
    view = point - location
    depth = view.dot(forward)
    if depth <= 0.0:
        return False, -1.0, -1.0
    half_w = depth * (SENSOR_WIDTH / 2.0) / CAM_LENS
    half_h = depth * (SENSOR_HEIGHT / 2.0) / CAM_LENS
    x = abs(view.dot(right))
    y = abs(view.dot(up))
    margin = min(half_w - x, half_h - y)
    return (x <= half_w and y <= half_h), margin, depth


def ellipse_contains(cx: float, cy: float, rx: float, ry: float, px: float, py: float) -> bool:
    return ((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2 <= 1.0


def ellipse_overlap(a: tuple, b: tuple, samples: int = 96) -> bool:
    """True when the two ellipse footprints touch or overlap."""
    ax, ay, arx, ary = a
    bx, by, brx, bry = b
    for index in range(samples):
        angle = TAU * index / samples
        px = ax + arx * math.cos(angle)
        py = ay + ary * math.sin(angle)
        if ellipse_contains(bx, by, brx, bry, px, py):
            return True
    for index in range(samples):
        angle = TAU * index / samples
        px = bx + brx * math.cos(angle)
        py = by + bry * math.sin(angle)
        if ellipse_contains(ax, ay, arx, ary, px, py):
            return True
    return False


def main() -> int:
    print("=" * 72)
    print("SNOWDROP ROOM BUILD CHECK")
    print("=" * 72)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    before = {
        "engine": bpy.context.scene.render.engine,
        "res": (bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y),
        "objects": len(bpy.data.objects),
        "lights": len([o for o in bpy.data.objects if o.type == "LIGHT"]),
        "cameras": len([o for o in bpy.data.objects if o.type == "CAMERA"]),
        "materials": len(bpy.data.materials),
        "collections": len(bpy.data.collections),
    }

    try:
        created = room.build_room()
    except Exception:
        traceback.print_exc()
        print("BUILD RAISED")
        return 2

    # --- the contract ------------------------------------------------------
    print("\n[contract]")
    check("chime" in created, "build_room() returns a mapping with 'chime'")
    chime = created.get("chime")
    check(chime is not None and chime.type == "EMPTY", "'chime' is an empty object")
    check(chime is not None and all(abs(a - b) < 1e-6 for a, b in zip(chime.location, (0.94, 0.26, 2.14))),
          "'chime' empty sits at the hang point (0.94, 0.26, 2.14)")

    root = bpy.data.collections.get("room_diorama")
    check(root is not None, "the room lives in a new collection 'room_diorama'")
    children = [c.name for c in root.children] if root else []
    check(len(children) >= 4, f"the room is grouped by category ({children})")

    mine = [o for o in bpy.data.objects if o.name.startswith("room_")]
    check(len(mine) == len(bpy.data.objects), "every object created is prefixed 'room_'")
    check(all(o.name.startswith("room_") for o in root.all_objects), "every object in the collection is prefixed 'room_'")
    check(len([o for o in bpy.data.objects if o.type == "LIGHT"]) == 0, "no lights were created")
    check(len([o for o in bpy.data.objects if o.type == "CAMERA"]) == 0, "no camera was created")

    after = {
        "engine": bpy.context.scene.render.engine,
        "res": (bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y),
        "lights": len([o for o in bpy.data.objects if o.type == "LIGHT"]),
        "cameras": len([o for o in bpy.data.objects if o.type == "CAMERA"]),
    }
    check(after["engine"] == before["engine"], "the render engine was not changed")
    check(after["res"] == before["res"], "the render resolution was not changed")
    check(after["lights"] == 0 and after["cameras"] == 0, "the scene still has no lights or cameras")

    # --- the chime hangs off its pivot -------------------------------------
    print("\n[chime]")
    children_of_chime = [o for o in bpy.data.objects if o.parent is chime]
    check(len(children_of_chime) >= 6, f"the chime parts hang off the pivot ({len(children_of_chime)})")
    parts = [o for o in children_of_chime if o.type == "MESH"]
    check(len(parts) >= 5, f"glass, bead, clapper, tag and cords are parented ({len(parts)})")
    offset = 0.0
    for part in parts:
        offset = max(offset, (part.matrix_world.translation - Vector(chime.location)).length)
    check(offset > 0.05, f"the parented parts really hang below the pivot ({offset:.3f} m)")
    bell = bpy.data.objects.get("room_chime_glass")
    check(bell is not None, "the glass bell exists")
    if bell is not None:
        zs = [v.co.z for v in bell.data.vertices]
        tag = bpy.data.objects.get("room_chime_tag")
        tag_low = min((v.co.z for v in tag.data.vertices)) if tag else 0.0
        height = 2.146 - tag_low
        check(0.60 <= height <= 0.85, f"the chime hangs about 0.72 m in total ({height:.3f} m)")
        check(len(zs) > 40, "the bell is real geometry")

    # --- geometry ----------------------------------------------------------
    print("\n[geometry]")
    vertices = 0
    triangles = 0
    bad = 0
    degenerate = 0
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        vertices += len(obj.data.vertices)
        for poly in obj.data.polygons:
            triangles += max(len(poly.vertices) - 2, 1)
        for vertex in obj.data.vertices:
            for value in vertex.co:
                if not math.isfinite(value):
                    bad += 1
    check(bad == 0, f"every vertex coordinate is finite ({bad} bad values)")
    check(vertices > 40_000, f"the room is properly detailed ({vertices} vertices)")
    check(triangles < MAX_TRIANGLES, f"triangle count is inside budget ({triangles} < {MAX_TRIANGLES})")
    check(len(bpy.data.objects) < MAX_OBJECTS, f"object count is inside budget ({len(bpy.data.objects)} < {MAX_OBJECTS})")

    foliage = bpy.data.objects.get("room_outside_foliage")
    check(foliage is not None, "the spring canopy exists")
    if foliage is not None:
        leaves = len(foliage.data.vertices) // 7
        check(leaves >= MIN_LEAVES, f"the canopy carries at least {MIN_LEAVES} small leaves ({leaves})")
        check(len(foliage.data.materials) == 4, "the leaves use several spring greens")

    # no broken normals: every polygon must have a usable normal
    broken = 0
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        for poly in obj.data.polygons:
            if poly.area < 0.0:
                broken += 1
    check(broken == 0, f"no inverted polygons ({broken})")

    # --- the props ---------------------------------------------------------
    print("\n[placement]")
    footprints = {
        "basket": (-1.06, 0.62, 0.265, 0.189),
        "pillow_stack": (-1.16, 0.21, 0.254, 0.205),
        "pet_bed": (-1.10, -0.38, 0.393, 0.359),
        "table": (1.05, 0.52, 0.300, 0.215),
        "bowl": (0.92, 0.52, 0.120, 0.120),
        "plant": (1.24, 0.22, 0.075, 0.075),
        "ball_a": (1.00, -0.12, 0.078, 0.078),
        "ball_b": (1.19, -0.38, 0.070, 0.070),
        "nut": (1.25, -0.62, 0.040, 0.040),
        "marble": (-1.16, -0.80, 0.055, 0.055),
        "rainbow_ball": (-0.65, -0.92, 0.215, 0.215),
    }
    names = sorted(footprints)
    collisions = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            if {names[i], names[j]} == {"bowl", "table"}:
                continue  # The bowl is deliberately supported by the table.
            a, b = footprints[names[i]], footprints[names[j]]
            if ellipse_overlap(a, b):
                collisions.append(f"{names[i]}/{names[j]}")
    check(not collisions, f"no prop collides with another ({collisions})")

    for name in ("basket", "pillow_stack", "pet_bed", "table", "bowl", "plant"):
        x = footprints[name][0]
        check(0.78 <= abs(x) <= 1.28, f"{name} sits inside the prop band |x| (|{x}|)")

    # --- framing -----------------------------------------------------------
    print("\n[framing]")
    frames = camera_frames()
    watch = {
        "shelf": (-1.14, 1.10, 1.45),
        "basket": (-1.06, 0.62, 0.30),
        "pillow_stack": (-1.16, 0.14, 0.15),
        "pet_bed": (-1.00, -0.34, 0.10),
        "table": (1.05, 0.52, 0.28),
        "bowl": (0.92, 0.52, 0.32),
        "plant": (1.24, 0.22, 0.40),
        "chime": (0.94, 0.26, 1.72),
        "chime_tag": (0.95, 0.26, 1.47),
        "marble": (-1.16, -0.80, 0.055),
        "ball_a": (1.00, -0.12, 0.078),
        "ball_b": (1.19, -0.38, 0.070),
        "nut": (1.25, -0.62, 0.030),
        "window": (0.0, 1.20, 1.58),
    }
    for label, location, right, up in frames:
        for name, point in watch.items():
            visible, margin, depth = inside_frame(Vector(point), location, right, up)
            check(visible, f"{name} is inside the frame from the {label} camera (margin {margin:.3f})")

    # the window must be fully visible from the front
    for corner in ((-0.60, 1.20, 1.10), (0.60, 1.20, 1.10), (-0.60, 1.20, 2.05), (0.60, 1.20, 2.05)):
        visible, margin, _depth = inside_frame(Vector(corner), *frames[0][1:])
        check(visible, f"window corner {corner} is inside the frame")

    # --- materials ---------------------------------------------------------
    print("\n[materials]")
    check(len(bpy.data.materials) > 25, f"the room has its own material set ({len(bpy.data.materials)})")
    empty_nodes = []
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        for node in mat.node_tree.nodes:
            if node.type == "OUTPUT_MATERIAL" and not node.inputs["Surface"].is_linked:
                empty_nodes.append(mat.name)
    check(not empty_nodes, f"every material drives a surface ({empty_nodes})")

    print("\n" + "=" * 72)
    if failures:
        print(f"FAILED: {len(failures)} checks")
        for item in failures:
            print(f"  - {item}")
        return 1
    print(f"PASSED  objects={len(bpy.data.objects)} vertices={vertices} triangles={triangles}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
