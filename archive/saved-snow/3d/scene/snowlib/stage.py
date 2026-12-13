"""Camera arc, lighting rig, render settings and the sleep/wish poses."""

from __future__ import annotations

import math
from typing import Sequence

import bpy
from mathutils import Vector

from . import character, config, geom, mats

Vec3 = tuple[float, float, float]


def arc_angle_degrees(frame: int) -> float:
    """Camera sweep for a given blender frame; 0 degrees is the front view."""
    first = 1 + config.FRAME_OFFSET - 1
    last = first + config.FRAME_COUNT - 1
    if first <= frame <= last:
        return (frame - (first + config.FRAME_COUNT // 2)) * (config.ARC_DEGREES * 2.0 / (config.FRAME_COUNT - 1))
    return 0.0


def build_camera() -> bpy.types.Object:
    """A camera that physically travels along an arc, aimed at the face."""
    data = bpy.data.cameras.new("Snow camera")
    camera = bpy.data.objects.new("Snow camera", data)
    geom.link(camera)
    bpy.context.scene.camera = camera
    data.lens = config.CAMERA_LENS
    data.sensor_width = 36.0
    data.clip_start = 0.05
    data.clip_end = 200.0
    data.dof.use_dof = True
    data.dof.aperture_fstop = config.APERTURE_FSTOP
    data.dof.aperture_blades = 7

    focus = bpy.data.objects.new("Focus on the hamster", None)
    geom.link(focus)
    focus.location = config.FOCUS_POINT
    focus.empty_display_size = 0.08
    data.dof.focus_object = focus

    last_frame = config.SLEEP_FRAME + 1
    for frame in range(1, last_frame + 1):
        angle = math.radians(arc_angle_degrees(frame))
        camera.location = (
            config.CAMERA_RADIUS * math.sin(angle),
            config.CAMERA_TARGET[1] - config.CAMERA_RADIUS * math.cos(angle),
            config.CAMERA_HEIGHT,
        )
        geom.look_at(camera, config.CAMERA_TARGET)
        camera.keyframe_insert("location", frame=frame)
        camera.keyframe_insert("rotation_euler", frame=frame)
    return camera


def build_ball(materials: dict[str, bpy.types.Material]) -> tuple[bpy.types.Object, bpy.types.Object]:
    """The glossy rainbow ball plus the warm lamp that lives inside it."""
    ball = geom.ellipsoid(
        "rainbow ball",
        config.BALL_CENTER,
        (config.BALL_RADIUS, config.BALL_RADIUS, config.BALL_RADIUS),
        materials["rainbow"],
        72,
        36,
    )
    data = bpy.data.lights.new("ball glow", "POINT")
    data.energy = 0.0
    data.color = (1.0, 0.62, 0.30)
    data.shadow_soft_size = 0.09
    glow = bpy.data.objects.new("ball glow", data)
    geom.link(glow)
    # The lamp sits just above the ball and slightly towards the face, so
    # the warm light actually falls on the cheeks and the paws.
    glow.location = (config.BALL_CENTER[0], config.BALL_CENTER[1] - 0.14, config.BALL_CENTER[2] + 0.20)
    geom.parent_keep_world(glow, ball)
    glow.visible_camera = False
    return ball, glow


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


def _point(
    name: str,
    location: Vec3,
    power: float,
    color: Vec3,
    radius: float = 0.05,
) -> bpy.types.Object:
    data = bpy.data.lights.new(name, "POINT")
    data.energy = power
    data.color = color
    data.shadow_soft_size = radius
    obj = bpy.data.objects.new(name, data)
    geom.link(obj)
    obj.location = location
    obj.visible_camera = False
    return obj


def build_lights(lamp_bulb: Vec3, tree_position: Vec3) -> dict[str, bpy.types.Object]:
    """Warm key from the left, cool window light from the right, plus rim."""
    created: dict[str, bpy.types.Object] = {}
    created["key"] = _area(
        "key warm softbox",
        (-2.45, -2.45, 2.30),
        (0.0, -0.10, 1.00),
        255.0,
        1.45,
        (1.0, 0.72, 0.46),
    )
    created["window"] = _area(
        "window moonlight",
        (1.15, 1.55, 2.10),
        (0.0, 0.05, 0.95),
        175.0,
        2.10,
        (0.42, 0.62, 1.0),
    )
    created["rim"] = _area(
        "cool rim light",
        (0.92, 1.30, 1.92),
        (0.0, 0.05, 1.10),
        68.0,
        0.42,
        (0.56, 0.74, 1.0),
    )
    created["catchlight"] = _area(
        "eye catchlight",
        (-0.85, -1.45, 1.78),
        (0.20, -0.35, 1.18),
        30.0,
        0.16,
        (1.0, 0.94, 0.86),
    )
    created["bounce"] = _area(
        "warm bounce",
        (-0.95, -2.10, 0.34),
        (0.0, 0.05, 0.62),
        30.0,
        1.30,
        (1.0, 0.82, 0.62),
    )
    created["lamp"] = _point(
        "desk lamp practical",
        (lamp_bulb[0] - 0.03, lamp_bulb[1] - 0.05, lamp_bulb[2] - 0.10),
        58.0,
        (1.0, 0.55, 0.20),
        0.08,
    )
    for index, height in enumerate((0.45, 0.82, 1.18)):
        created[f"tree_{index}"] = _point(
            f"tree light {index}",
            (tree_position[0], tree_position[1] - 0.06, height),
            6.5,
            (1.0, 0.66, 0.22),
            0.12,
        )
    created["star"] = _point(
        "star light",
        (tree_position[0], tree_position[1], 1.60),
        2.6,
        (1.0, 0.80, 0.38),
        0.04,
    )
    created["moonlight"] = _area(
        "moonlight on the snow",
        (3.0, 9.5, 5.4),
        (-1.0, 9.0, 0.0),
        420.0,
        6.0,
        (0.50, 0.66, 1.0),
    )
    return created


def setup_world() -> None:
    """A very dark blue ambient; the night comes from the sky dome."""
    world = bpy.data.worlds.new("winter night")
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.020, 0.030, 0.060, 1.0)
    background.inputs["Strength"].default_value = 0.25
    bpy.context.scene.world = world


def setup_render(samples: int, resolution: tuple[int, int], threshold: float = 0.02) -> None:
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
    scene.cycles.transmission_bounces = 6
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.blur_glossy = 1.2
    scene.cycles.use_persistent_data = True
    scene.render.use_persistent_data = True
    scene.render.resolution_x = resolution[0]
    scene.render.resolution_y = resolution[1]
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.use_motion_blur = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.view_settings.view_transform = "AgX"
    for look in ("AgX - Punchy", "AgX - Medium High Contrast", "None"):
        try:
            scene.view_settings.look = look
            break
        except TypeError:
            continue
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0


def animate_states(
    created: dict[str, bpy.types.Object],
    ball: bpy.types.Object,
    ball_glow: bpy.types.Object,
    ball_strength_socket,
    bulb_strength_socket,
    tree_lights: Sequence[bpy.types.Object],
) -> None:
    """Key the sleeping and wishing poses into the same scene.

    Frames 1-25 are the parallax sweep, frame 30 sleeps and frame 31 wishes.
    """
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = config.SLEEP_FRAME + 1
    scene.render.fps = 24

    sleep = config.SLEEP_FRAME
    wish = config.WISH_FRAME

    # The open eye is replaced by a closed lid and a lash arc at sleep.
    for side in (-1, 1):
        obj = created[f"eye_{side}"]
        for frame, hidden in ((1, False), (sleep - 1, False), (sleep, True), (wish, False), (sleep + 2, False)):
            obj.hide_render = hidden
            obj.keyframe_insert("hide_render", frame=frame)
        geom.set_constant_interpolation(obj, "hide_render")
        for name in (f"closed_lid_{side}", f"lash_{side}"):
            obj = created[name]
            for frame, hidden in ((1, True), (sleep - 1, True), (sleep, False), (wish, True), (sleep + 2, True)):
                obj.hide_render = hidden
                obj.keyframe_insert("hide_render", frame=frame)
            geom.set_constant_interpolation(obj, "hide_render")

    # The head tips forward a little while asleep.
    head = created["head"]
    base_rotation = tuple(head.rotation_euler)
    for frame, tilt in ((1, 0.0), (sleep - 1, 0.0), (sleep, -0.075), (wish, 0.0), (sleep + 2, 0.0)):
        head.rotation_euler = (base_rotation[0] + tilt, base_rotation[1], base_rotation[2])
        head.keyframe_insert("rotation_euler", frame=frame)

    # The paws lift the ball a little higher while asleep.
    ball_base = config.BALL_CENTER[2]
    for frame, lift in ((1, 0.0), (sleep - 1, 0.0), (sleep, 0.058), (wish, 0.0), (sleep + 2, 0.0)):
        ball.location = (config.BALL_CENTER[0], config.BALL_CENTER[1], ball_base + lift)
        ball.keyframe_insert("location", frame=frame)
        for side in (-1, 1):
            paw = created[f"paw_{side}"]
            paw.location = (
                character.PAW_CENTER[0] * side,
                character.PAW_CENTER[1],
                character.PAW_CENTER[2] + lift,
            )
            paw.keyframe_insert("location", frame=frame)
            arm = created[f"arm_{side}"]
            arm.location = (
                character.ARM_CENTER[0] * side,
                character.ARM_CENTER[1],
                character.ARM_CENTER[2] + lift * 0.45,
            )
            arm.keyframe_insert("location", frame=frame)

    # The ball lights the face and paws while asleep, and glows for the wish.
    for frame, energy in ((1, 0.0), (sleep - 1, 0.0), (sleep, 7.5), (wish, 2.0), (sleep + 2, 0.0)):
        ball_glow.data.energy = energy
        ball_glow.data.keyframe_insert("energy", frame=frame)
    for frame, strength in ((1, 0.0), (sleep - 1, 0.0), (sleep, 0.55), (wish, 0.95), (sleep + 2, 0.0)):
        ball_strength_socket.default_value = strength
        ball_strength_socket.keyframe_insert("default_value", frame=frame)

    # The tree lights come up for the wish.
    for light in tree_lights:
        base = 6.5
        for frame, power in ((1, base), (sleep - 1, base), (sleep, base), (wish, base * 2.6), (sleep + 2, base)):
            light.data.energy = power
            light.data.keyframe_insert("energy", frame=frame)
    for frame, strength in ((1, 4.0), (sleep - 1, 4.0), (sleep, 4.0), (wish, 9.0), (sleep + 2, 4.0)):
        bulb_strength_socket.default_value = strength
        bulb_strength_socket.keyframe_insert("default_value", frame=frame)
