"""Write the browser's copy of the scene.

The browser cannot read a .blend, so the build writes a small binary of
meshes and a JSON manifest of nodes and constants.  Everything in it comes
out of the same build that makes the picture, so the two cannot drift.

The binary holds, for every mesh in order: positions, normals, uvs,
colours and indices, all 32 bit.  The manifest says where each mesh is in
that file and what each node is.
"""

from __future__ import annotations

import json
import os
import struct
from typing import Sequence

import bpy
import numpy as np
from mathutils import Vector

from . import character, config, fur, geom, plates

Vec3 = tuple[float, float, float]

FLOAT = "<f"
UINT = "<I"


class BinaryWriter:
    """A little binary writer for the mesh payload."""

    def __init__(self) -> None:
        self.chunks: list[bytes] = []
        self.offset = 0

    def write(self, payload: bytes) -> int:
        start = self.offset
        self.chunks.append(payload)
        self.offset += len(payload)
        return start

    def data(self) -> bytes:
        return b"".join(self.chunks)


def mesh_arrays(obj: bpy.types.Object) -> tuple[np.ndarray, ...]:
    """The positions, normals, uvs, colours and triangle indices of a mesh."""
    mesh = obj.data
    count = len(mesh.vertices)
    positions = np.empty(count * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", positions)
    positions = positions.reshape(-1, 3)

    normals = np.empty(count * 3, dtype=np.float32)
    try:
        mesh.vertex_normals.foreach_get("vector", normals)
    except (AttributeError, RuntimeError):
        normals = np.zeros(count * 3, dtype=np.float32)
    normals = normals.reshape(-1, 3)

    uvs = np.zeros((count, 2), dtype=np.float32)
    layer = mesh.uv_layers.active
    if layer is not None:
        buffer = np.empty(len(mesh.loops) * 2, dtype=np.float32)
        layer.data.foreach_get("uv", buffer)
        buffer = buffer.reshape(-1, 2)
        for loop in mesh.loops:
            uvs[loop.vertex_index] = buffer[loop.index]

    # The browser wants triangles, not the four sided loops.
    mesh.calc_loop_triangles()
    triangles = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", triangles)

    colours = np.ones((count, 4), dtype=np.float32)
    return positions, normals, uvs, colours, triangles


def write_mesh(writer: BinaryWriter, obj: bpy.types.Object) -> dict[str, int]:
    """Write one mesh and describe where it landed."""
    positions, normals, uvs, colours, indices = mesh_arrays(obj)
    start = writer.offset
    writer.write(positions.astype("<f4").tobytes())
    writer.write(normals.astype("<f4").tobytes())
    writer.write(uvs.astype("<f4").tobytes())
    writer.write(colours.astype("<f4").tobytes())
    writer.write(indices.astype("<u4").tobytes())
    return {
        "offset": start,
        "vertexCount": int(len(positions)),
        "indexCount": int(len(indices)),
    }


def world_transform(obj: bpy.types.Object) -> dict[str, list[float]]:
    """The object's world transform, split into position, rotation and scale."""
    matrix = obj.matrix_world
    location, rotation, scale = matrix.decompose()
    return {
        "position": [round(float(v), 6) for v in location],
        "quaternion": [round(float(v), 6) for v in rotation],
        "scale": [round(float(v), 6) for v in scale],
    }


def convert_curves(objects: Sequence[bpy.types.Object]) -> None:
    """Turn the curve based parts into meshes, so they can travel."""
    curves = [obj for obj in objects if obj.type == "CURVE"]
    if not curves:
        return
    bpy.ops.object.select_all(action="DESELECT")
    for obj in curves:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = curves[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.select_all(action="DESELECT")


def export(
    plate_camera,
    created: dict[str, object],
    ball: bpy.types.Object,
    atlas_path: str,
    ball_texture_path: str,
    room_path: str,
) -> dict[str, object]:
    """Write the binary and the manifest, and return the manifest."""
    os.makedirs(config.ASSETS_DIR, exist_ok=True)
    writer = BinaryWriter()
    meshes: dict[str, dict[str, int]] = {}
    nodes: list[dict[str, object]] = []

    def add_mesh(name: str, obj: bpy.types.Object) -> None:
        meshes[name] = write_mesh(writer, obj)

    def add_node(
        name: str,
        mesh_name: str,
        group: str,
        obj: bpy.types.Object,
        material: str,
    ) -> None:
        node = {"name": name, "mesh": mesh_name, "group": group, "material": material}
        node.update(world_transform(obj))
        nodes.append(node)

    # --- the body and its coat --------------------------------------------
    body = created["body"]
    add_mesh("body", body)
    add_node("body", "body", "body", body, "skin")

    atlas = plates.load_plate(atlas_path)
    sampler = plates.colour_sampler(atlas, plate_camera, config.CREAM_DEFAULT)
    verts, normals, indices, colours = fur.build_web_fur(
        "web coat",
        body,
        int(config.WEB_FUR_COUNT),
        config.FUR_BODY_LENGTH,
        seed=11,
        flow=(0.0, 0.0, -1.0),
        flow_center=(0.0, 0.0, 0.55),
        flow_outward=0.62,
        flow_strength=0.74,
        noise_scale=3.1,
        noise_strength=0.28,
        colour_sampler=sampler,
    )
    coat = geom.mesh_object(
        "web coat",
        verts.tolist(),
        [tuple(int(i) for i in face) for face in indices.reshape(-1, 4).tolist()],
        None,
        True,
    )
    colour_attribute = coat.data.color_attributes.new(
        name="fur_tint", type="FLOAT_COLOR", domain="POINT"
    )
    if colours is None:
        colours = np.ones((len(verts), 4), dtype=np.float32)
    colour_attribute.data.foreach_set(
        "color", np.ascontiguousarray(colours, dtype=np.float32).ravel()
    )
    coat.data.materials.clear()
    add_mesh("coat", coat)
    add_node("coat", "coat", "body", body, "coat")
    bpy.data.objects.remove(coat, do_unlink=True)

    # --- the head ----------------------------------------------------------
    for side in (-1, 1):
        for key, material in (
            (f"ear_{side}", "skin"),
            (f"inner_ear_{side}", "pink"),
            (f"eye_{side}", "eye"),
            (f"pupil_{side}", "pupil"),
            (f"lid_{side}", "lid"),
            (f"glint_{side}", "glint"),
        ):
            if key not in created:
                continue
            obj = created[key]
            add_mesh(key, obj)
            add_node(key, key, "head", obj, material)
        for index in range(3):
            key = f"whisker_{side}_{index}"
            if key not in created:
                continue
            obj = created[key]
            add_mesh(key, obj)
            add_node(key, key, "head", obj, "whisker")
    if "curl" in created:
        add_mesh("curl", created["curl"])
        add_node("curl", "curl", "head", created["curl"], "skin")

    # --- the arms and the paws ---------------------------------------------
    for side in (-1, 1):
        for key, material in (
            (f"arm_{side}", "arm"),
            (f"paw_{side}", "cream"),
            (f"finger_{side}_0", "pink"),
            (f"finger_{side}_1", "pink"),
            (f"finger_{side}_2", "pink"),
        ):
            if key not in created:
                continue
            obj = created[key]
            add_mesh(key, obj)
            add_node(key, key, "armR" if side < 0 else "armL", obj, material)

    # --- the feet ----------------------------------------------------------
    for side in (-1, 1):
        for key in [f"foot_{side}"] + [f"toe_{side}_{i}" for i in range(3)]:
            if key not in created:
                continue
            obj = created[key]
            add_mesh(key, obj)
            add_node(key, key, "feet", obj, "pink")

    # --- the ball ----------------------------------------------------------
    add_mesh("ball", ball)
    add_node("ball", "ball", "ball", ball, "ball")

    binary_path = os.path.join(config.ASSETS_DIR, "scene.bin")
    with open(binary_path, "wb") as handle:
        handle.write(writer.data())

    eyes = []
    for side in (-1, 1):
        eye = created.get(f"eye_{side}")
        if eye is None or "centre" not in eye:
            continue
        eyes.append(
            {
                "side": side,
                "centre": [round(float(v), 6) for v in eye["centre"]],
                "normal": [round(float(v), 6) for v in eye["normal"]],
                "radius": round(float(eye["radius"]), 6),
            }
        )

    # The forearm is drawn from the shoulder to the palm, so the browser
    # needs both ends and the length it was built at.
    arms = {}
    for side in (-1, 1):
        shoulder = Vector(config.SHOULDER[side])
        palm = character.limb_pose(side, config.BALL_CENTER, config.BALL_RADIUS)["palm"]
        arms[str(side)] = {
            "shoulder": [round(float(v), 6) for v in shoulder],
            "restLength": round(float((palm - shoulder).length), 6),
        }

    manifest: dict[str, object] = {
        "camera": plate_camera.manifest(),
        "meshes": meshes,
        "nodes": nodes,
        "textures": {
            "atlas": os.path.basename(atlas_path),
            "ball": os.path.basename(ball_texture_path),
            "room": os.path.basename(room_path),
            "neutral": os.path.basename(config.PLATE_NEUTRAL),
        },
        "constants": {
            "headPivot": [round(float(v), 6) for v in config.HEAD_PIVOT],
            "headTiltAngle": config.HEAD_TILT_ANGLE,
            "headTiltPitch": config.HEAD_TILT_PITCH,
            "neckBlendLow": config.NECK_BLEND_LOW,
            "neckBlendHigh": config.NECK_BLEND_HIGH,
            "ballRadius": config.BALL_RADIUS,
            "ballCentre": [round(float(v), 6) for v in config.BALL_CENTER],
            "ballTiltCentre": [round(float(v), 6) for v in config.BALL_TILT_CENTER],
            "shoulder": {
                "-1": [round(float(v), 6) for v in config.SHOULDER[-1]],
                "1": [round(float(v), 6) for v in config.SHOULDER[1]],
            },
            "arms": arms,
            "fingerSweep": list(character.FINGER_SWEEP),
            "fingerRise": list(character.FINGER_RISE),
            "eyes": eyes,
            "furLength": config.FUR_BODY_LENGTH,
            "characterHeight": config.CHARACTER_HEIGHT,
        },
    }

    manifest_path = os.path.join(config.ASSETS_DIR, "scene.json")
    with open(manifest_path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=1, sort_keys=True)

    # The textures travel beside the manifest; the build step inlines them.
    import shutil

    for source in (atlas_path, ball_texture_path, room_path, config.PLATE_NEUTRAL):
        if os.path.exists(source):
            shutil.copyfile(source, os.path.join(config.ASSETS_DIR, os.path.basename(source)))

    return manifest
