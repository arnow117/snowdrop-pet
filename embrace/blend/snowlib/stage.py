"""Camera, lights, the room plate and the render settings.

The room is the reference photograph.  It is composited behind the render
as a real background, and the character stands on a real shadow catcher, so
the contact shadow under the squirrel and under the ball is computed by the
renderer instead of being painted on.

The view transform is Standard, not AgX: the room plate is already a
finished picture, and a filmic transform would push it away from itself.
"""

from __future__ import annotations

import math
from typing import Sequence

import bpy
from mathutils import Vector

from . import config, geom

Vec3 = tuple[float, float, float]


def build_camera(plate_camera) -> bpy.types.Object:
    """A level long lens, driven by the shared camera description."""
    data = bpy.data.cameras.new("Embrace camera")
    camera = bpy.data.objects.new("Embrace camera", data)
    geom.link(camera)
    bpy.context.scene.camera = camera
    plate_camera.apply_to(camera)
    data.dof.use_dof = True
    data.dof.aperture_fstop = config.APERTURE_FSTOP
    data.dof.aperture_blades = config.APERTURE_BLADES

    focus = bpy.data.objects.new("Focus on the eyes", None)
    geom.link(focus)
    focus.location = (0.0, -0.34, config.EYE_Z)
    focus.empty_display_size = 0.08
    data.dof.focus_object = focus
    return camera


def build_ball(materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """The one striped ball."""
    ball = geom.ellipsoid(
        "rainbow ball",
        config.BALL_CENTER,
        (config.BALL_RADIUS,) * 3,
        materials["ball"],
        64,
        32,
    )
    return ball


def _area(
    name: str,
    location: Vec3,
    target: Vec3,
    power: float,
    size: float,
    color: Vec3,
) -> bpy.types.Object:
    data = bpy.data.lights.new(name, "AREA")
    data.energy = power
    data.shape = "DISK"
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    geom.link(obj)
    obj.location = location
    geom.look_at(obj, target)
    obj.visible_camera = False
    return obj


def build_lights() -> dict[str, bpy.types.Object]:
    """The light of the room in the plate.

    The window sits behind and to the left, so the sun rims the squirrel's
    head and shoulders.  The room itself is bright, so a wide soft light
    from the front does the modelling, and a small box puts the catchlight
    in the eye.
    """
    created: dict[str, bpy.types.Object] = {}
    scale = config.LIGHT_SCALE
    created["sun"] = _area(
        "warm window sun",
        (-2.55, 3.10, 3.35),
        (-0.05, 0.10, 1.05),
        1500.0 * scale,
        1.80,
        (1.0, 0.86, 0.66),
    )
    created["key"] = _area(
        "soft room key",
        (-1.75, -2.95, 2.55),
        (0.0, -0.15, 1.05),
        900.0 * scale,
        3.20,
        (1.0, 0.96, 0.92),
    )
    created["bounce"] = _area(
        "floor bounce",
        (0.15, -1.25, 0.12),
        (0.0, -0.30, 0.75),
        55.0 * scale,
        3.00,
        (1.0, 0.93, 0.85),
    )
    created["catchlight"] = _area(
        "eye catchlight",
        (-0.78, -1.95, 1.62),
        (0.0, -0.36, config.EYE_Z),
        45.0 * config.CATCHLIGHT_SCALE,
        0.16,
        (1.0, 0.98, 0.96),
    )
    created["rim"] = _area(
        "cool back rim",
        (1.55, 1.90, 2.30),
        (0.05, 0.0, 1.10),
        260.0 * scale,
        1.40,
        (0.70, 0.82, 1.0),
    )
    return created


def setup_world() -> None:
    """A bright pale ambient: the light bouncing round a white room."""
    world = bpy.data.worlds.new("bright little room")
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.66, 0.72, 0.84, 1.0)
    background.inputs["Strength"].default_value = 0.42
    bpy.context.scene.world = world


def build_shadow_catcher(materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """The floor the contact shadow lands on.

    It is a shadow catcher, so it is invisible apart from the shadow it
    receives, and the room plate shows through everywhere else.
    """
    builder = geom.MeshBuilder()
    half = config.ROOM_HALF_WIDTH
    verts = [
        (-half, config.ROOM_FRONT_Y, config.ROOM_FLOOR_Z),
        (half, config.ROOM_FRONT_Y, config.ROOM_FLOOR_Z),
        (half, config.ROOM_BACK_Y, config.ROOM_FLOOR_Z),
        (-half, config.ROOM_BACK_Y, config.ROOM_FLOOR_Z),
    ]
    builder.add(verts, [(0, 1, 2, 3)])
    floor = builder.build("shadow catcher floor", [materials["floor"]], smooth=False)
    floor.is_shadow_catcher = True
    return floor


def setup_render(
    samples: int,
    resolution: int,
    threshold: float = 0.02,
) -> None:
    """Cycles on Metal with denoising and a fast sample budget."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = threshold
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except TypeError:
        pass
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 8
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.blur_glossy = 0.1
    scene.render.use_persistent_data = True
    scene.render.resolution_x = resolution
    scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.use_motion_blur = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    # The room plate is already a finished picture; a filmic transform
    # would push it away from itself.
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0


def setup_compositor(room_image: bpy.types.Image) -> None:
    """Put the room plate behind the render.

    The plate is 1254 square and the render is not, so the plate is scaled
    to the render size before it is put behind; otherwise a 512 render would
    show a cropped corner of the room.
    """
    scene = bpy.context.scene
    scene.use_nodes = True
    tree = scene.node_tree
    tree.nodes.clear()

    layers = tree.nodes.new("CompositorNodeRLayers")
    layers.location = (-620, 120)
    room = tree.nodes.new("CompositorNodeImage")
    room.location = (-620, -180)
    room.image = room_image
    scale = tree.nodes.new("CompositorNodeScale")
    scale.location = (-380, -180)
    scale.space = "RENDER_SIZE"
    over = tree.nodes.new("CompositorNodeAlphaOver")
    over.location = (-120, 0)
    over.inputs[0].default_value = 1.0
    composite = tree.nodes.new("CompositorNodeComposite")
    composite.location = (200, 0)
    tree.links.new(room.outputs["Image"], scale.inputs["Image"])
    tree.links.new(scale.outputs["Image"], over.inputs[1])
    tree.links.new(layers.outputs["Image"], over.inputs[2])
    tree.links.new(over.outputs["Image"], composite.inputs["Image"])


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
