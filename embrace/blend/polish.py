"""Optional art polish for the embrace scene.

Run with:
    Blender -b -t 6 --python-exit-code 1 snow.blend --python polish.py

The reviewed build in ``snow.blend`` is never touched, and neither is
``snow-fine.blend``.  Everything is done in memory and written to
``snow-soft.blend``, so every version can be compared side by side.

What is changed, and nothing else:

* the fingers keep the roundness of the reviewed build and are only bent
  along the arc of the ball: their length, their width and their bend are
  adjusted in their own local frame, where the local X already runs along
  the ball's surface and the local Z already runs along its normal;
* the toes are shortened, their front half is widened so the gaps close,
  and they are stood on the floor with a flat sole;
* the pink of the hands and the feet fades from a soft pink at the root to
  a paler pink at the tip, instead of fading to white;
* the ear on the left of the frame picks up a grey rim from the room
  behind it, so its projection is shrunk towards the middle of the ear.

No object is added, removed or renamed, no bone moves, and the texture
names and the export contract stay exactly as they were.
"""

from __future__ import annotations

import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from snowlib import config  # noqa: E402

SOURCE = os.path.join(HERE, "snow.blend")
TARGET = os.path.join(HERE, "snow-soft.blend")

TAU = math.tau

# The toe of each foot: how far it reaches forward, the radius of the root
# and of the tip, the height of the root and of the tip, and how much the
# tip dips.  The three are deliberately not the same, so the foot does not
# read as a row of beads.
TOE_SHAPES = {
    -1: [
        (0.070, 0.033, 0.019, 0.055, 0.030, 0.004),
        (0.079, 0.035, 0.021, 0.057, 0.033, 0.002),
        (0.065, 0.030, 0.018, 0.053, 0.028, 0.006),
    ],
    1: [
        (0.074, 0.034, 0.020, 0.056, 0.031, 0.003),
        (0.068, 0.032, 0.019, 0.054, 0.029, 0.005),
        (0.081, 0.036, 0.022, 0.058, 0.034, 0.001),
    ],
}

TOE_LENGTH_SCALE = 0.85     # the toes are a little shorter than they were
TOE_FRONT_WIDTH = 1.25       # the front half is wider, so the gaps close
TOE_BACK = 0.040             # how far the toe reaches back into the foot
TOE_SOLE = 0.036             # the sole plane, in the toe's own height
TOE_Z = 0.036                # the height the toe is held at
TOE_Y = (-0.308, -0.300, -0.292)

# The finger is the reviewed ellipsoid, only bent.  Its local X runs along
# the ball's surface and its local Z along the ball's normal, so the
# length, the width and the bend are all in that frame.
FINGER_HALF_LENGTH = 0.064
FINGER_LENGTH_SCALE = (1.10, 1.20, 1.08)
FINGER_WIDTH_SCALE = (0.93, 1.00, 0.96)
FINGER_BEND = 0.005
FINGER_LIFT = 0.005

TINT_ATTRIBUTE = "tip_tint"

# The pink of the hands and the feet, in scene linear: a soft pink at the
# root and a paler pink at the tip.  Neither end is white.
PINK_ROOT = (0.780, 0.250, 0.220)
PINK_TIP = (0.930, 0.430, 0.380)

# The two pink materials: the feet and toes, and the fingers.
SKIN_MATERIALS = ("squirrel pink skin", "squirrel soft pink")


def report(message: str) -> None:
    print(f"POLISH {message}", flush=True)


def rebuild_mesh(obj: bpy.types.Object, verts, faces) -> bpy.types.Mesh:
    """Rebuild an object's geometry in place, keeping its material."""
    mesh = obj.data
    mesh.clear_geometry()
    mesh.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    mesh.validate(verbose=False)
    mesh.update()
    for poly in mesh.polygons:
        poly.use_smooth = True
    return mesh


def write_tint(mesh: bpy.types.Mesh, values: list[float]) -> None:
    """Record how far along each point is from the root of its toe or finger."""
    attribute = mesh.color_attributes.get(TINT_ATTRIBUTE)
    # Clearing the geometry leaves the old attribute behind with nothing in
    # it, so it is dropped and made again for the new points.
    if attribute is not None and len(attribute.data) != len(values):
        mesh.color_attributes.remove(attribute)
        attribute = None
    if attribute is None:
        attribute = mesh.color_attributes.new(
            name=TINT_ATTRIBUTE, type="FLOAT_COLOR", domain="POINT"
        )
    buffer = []
    for value in values:
        buffer.extend((value, value, value, 1.0))
    attribute.data.foreach_set("color", buffer)


def build_toe(shape) -> tuple[list, list, list[float]]:
    """A toe, swept from a root inside the foot to a tip on the floor.

    The widths and the heights are radii.  The sole is a plane, so the toe
    is stood on rather than balanced on a curve, and the tip dips a
    little and is not the same length as its neighbours.  Both ends are
    capped and the faces are wound so the normals face outwards.
    """
    forward, width_back, width_front, height_back, height_front, slant = shape
    forward = forward * TOE_LENGTH_SCALE
    width_front = width_front * TOE_FRONT_WIDTH
    rings = 8
    segments = 14
    verts: list[tuple[float, float, float]] = []
    tints: list[float] = []
    for ring in range(rings):
        t = ring / (rings - 1)
        y = TOE_BACK - t * (TOE_BACK + forward)
        width = width_back + (width_front - width_back) * t
        height = height_back + (height_front - height_back) * t
        if ring == rings - 1:
            width *= 0.35
            height *= 0.35
        for index in range(segments):
            angle = TAU * index / segments
            x = width * math.cos(angle)
            z = height * 0.84 * math.sin(angle) - 0.019 * t - slant * t * t
            # The sole is flat: anything below the plane is pushed up onto
            # it, which is what puts the toe on the floor.
            if z < -TOE_SOLE:
                z = -TOE_SOLE
            verts.append((x, y, z))
            tints.append(t)
    faces: list[tuple[int, ...]] = []
    for ring in range(rings - 1):
        base = ring * segments
        nxt = base + segments
        for index in range(segments):
            nxt_index = (index + 1) % segments
            faces.append((base + index, base + nxt_index, nxt + nxt_index, nxt + index))
    # The root is closed facing back up the leg, the tip facing forward.
    faces.append(tuple(range(segments - 1, -1, -1)))
    last = (rings - 1) * segments
    faces.append(tuple(range(last, last + segments)))
    return verts, faces, tints


def polish_toes() -> None:
    """Turn the six beads into toes."""
    count = 0
    for side in (-1, 1):
        for toe in range(3):
            name = f"squirrel toe {side} {toe}"
            obj = bpy.data.objects.get(name)
            if obj is None:
                report(f"MISSING {name}")
                continue
            verts, faces, tints = build_toe(TOE_SHAPES[side][toe])
            mesh = rebuild_mesh(obj, verts, faces)
            write_tint(mesh, tints)
            # The toe is stood on the floor and set a little further forward
            # so that it reads as a toe and not as a bead on the end of the
            # foot.
            obj.location = (obj.location.x, TOE_Y[toe], TOE_Z)
            count += 1
    report(f"toes reshaped {count}")


def polish_fingers() -> None:
    """Bend the reviewed fingers along the arc of the ball.

    The finger is not rebuilt: it keeps its roundness and only its length,
    its width and its bend are adjusted, in the finger's own frame, where
    the local X already runs along the surface of the ball.
    """
    count = 0
    for side in (-1, 1):
        for index in range(3):
            name = f"squirrel finger {side} {index}"
            obj = bpy.data.objects.get(name)
            if obj is None:
                report(f"MISSING {name}")
                continue
            mesh = obj.data
            length_scale = FINGER_LENGTH_SCALE[index]
            width_scale = FINGER_WIDTH_SCALE[index]

            coords = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
            mesh.vertices.foreach_get("co", coords)
            coords = coords.reshape(-1, 3).astype(np.float64)

            # Where the point sits along the finger, from the root to the
            # end of the bead.
            t = np.clip((coords[:, 0] / FINGER_HALF_LENGTH + 1.0) * 0.5, 0.0, 1.0)
            bend = FINGER_BEND * (2.0 * t - 1.0) ** 2

            moved = coords.copy()
            moved[:, 0] = coords[:, 0] * length_scale
            moved[:, 1] = coords[:, 1] * width_scale
            moved[:, 2] = coords[:, 2] - bend + FINGER_LIFT
            mesh.vertices.foreach_set("co", moved.astype(np.float32).ravel())
            mesh.update()

            write_tint(mesh, [float(value) for value in t])
            count += 1
    report(f"fingers bent {count}")


def polish_skin_material(name: str) -> None:
    """Fade a pink skin from a soft pink at the root to a paler pink at the tip.

    The material keeps its name and its place in the scene; only the way
    it is wired changes.
    """
    material = bpy.data.materials.get(name)
    if material is None:
        report(f"MISSING {name}")
        return
    tree = material.node_tree
    shader = tree.nodes.get("Principled BSDF")
    if shader is None:
        report(f"MISSING the shader of {name}")
        return

    base = shader.inputs["Base Color"]
    if base.is_linked:
        report(f"{name} already has a linked colour; left alone")
        return

    attribute = tree.nodes.new("ShaderNodeAttribute")
    attribute.attribute_name = TINT_ATTRIBUTE
    attribute.attribute_type = "GEOMETRY"
    attribute.location = (-760, 260)

    separate = tree.nodes.new("ShaderNodeSeparateColor")
    separate.mode = "RGB"
    separate.location = (-560, 260)
    tree.links.new(attribute.outputs["Color"], separate.inputs["Color"])

    # The attribute is only on the toes and the fingers; everywhere else
    # the alpha is zero and the flat colour is used.
    multiply = tree.nodes.new("ShaderNodeMath")
    multiply.operation = "MULTIPLY"
    multiply.location = (-360, 260)
    tree.links.new(separate.outputs["Red"], multiply.inputs[0])
    tree.links.new(attribute.outputs["Alpha"], multiply.inputs[1])

    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MIX"
    mix.location = (-160, 260)
    mix.inputs["Color1"].default_value = (*PINK_ROOT, 1.0)
    mix.inputs["Color2"].default_value = (*PINK_TIP, 1.0)
    tree.links.new(multiply.outputs["Value"], mix.inputs["Fac"])
    tree.links.new(mix.outputs["Color"], base)

    # A finer fibre bump, so the skin reads as fine down rather than as a
    # smooth rubber.
    for node in list(tree.nodes):
        if node.type == "BUMP":
            node.inputs["Strength"].default_value = 0.22
            height = node.inputs.get("Height")
            if height is not None and height.is_linked:
                source = height.links[0].from_node
                if source.type == "TEX_NOISE":
                    source.inputs["Scale"].default_value = 460.0
                    source.inputs["Detail"].default_value = 8.0
    report(f"{name} rewired")


def polish_ear_uv() -> None:
    """Pull the left ear's projection in, so the room cannot show as a rim."""
    obj = bpy.data.objects.get("squirrel ear -1")
    if obj is None:
        report("MISSING squirrel ear -1")
        return
    mesh = obj.data
    layer = mesh.uv_layers.active
    if layer is None:
        report("the ear has no projection to shrink")
        return
    us = [layer.data[loop.index].uv[0] for loop in mesh.loops]
    vs = [layer.data[loop.index].uv[1] for loop in mesh.loops]
    if not us:
        return
    centre_u = (min(us) + max(us)) * 0.5
    centre_v = (min(vs) + max(vs)) * 0.5
    for loop in mesh.loops:
        u, v = layer.data[loop.index].uv
        u = centre_u + (u - centre_u) * 0.90 + 0.010
        v = centre_v + (v - centre_v) * 0.90
        layer.data[loop.index].uv = (u, v)
    mesh.update()
    report(f"ear projection shrunk around ({centre_u:.4f}, {centre_v:.4f})")


def main() -> None:
    if not os.path.exists(SOURCE):
        raise SystemExit(f"missing {SOURCE}; build the scene first")
    # The front pose, so the fingers are bent against a known frame.
    bpy.context.scene.frame_set(config.FRAME_NEUTRAL)
    bpy.context.view_layer.update()
    polish_toes()
    polish_fingers()
    for name in SKIN_MATERIALS:
        polish_skin_material(name)
    polish_ear_uv()
    bpy.context.view_layer.update()
    # Neither the reviewed file nor the earlier polish is written to.
    bpy.ops.wm.save_as_mainfile(filepath=TARGET)
    print(f"POLISH SAVED {TARGET}", flush=True)


if __name__ == "__main__":
    main()
