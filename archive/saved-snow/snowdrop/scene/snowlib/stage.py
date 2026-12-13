"""Camera, lighting and the poses for the snowdrop scene."""

from __future__ import annotations

import math
from typing import Sequence

import bpy
from mathutils import Vector

from . import character, config, geom, mats, motion

Vec3 = tuple[float, float, float]


def arc_angle_degrees(frame: int) -> float:
    """Camera sweep for a given blender frame; 0 degrees is the front view."""
    first = 1
    last = first + config.FRAME_COUNT - 1
    if first <= frame <= last:
        return (frame - (first + config.FRAME_COUNT // 2)) * (config.ARC_DEGREES * 2.0 / (config.FRAME_COUNT - 1))
    return 0.0


def build_camera() -> bpy.types.Object:
    """A long lens on a real arc, aimed at the face."""
    data = bpy.data.cameras.new("Snowdrop camera")
    camera = bpy.data.objects.new("Snowdrop camera", data)
    geom.link(camera)
    bpy.context.scene.camera = camera
    data.lens = config.CAMERA_LENS
    data.sensor_width = 36.0
    data.sensor_fit = "HORIZONTAL"
    data.clip_start = 0.05
    data.clip_end = 200.0
    data.dof.use_dof = True
    data.dof.aperture_fstop = config.APERTURE_FSTOP
    data.dof.aperture_blades = config.APERTURE_BLADES

    focus = bpy.data.objects.new("Focus on the eyes", None)
    geom.link(focus)
    focus.location = config.FOCUS_POINT
    focus.empty_display_size = 0.08
    data.dof.focus_object = focus

    for frame in range(1, config.SLEEP_FRAME + 2):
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


def build_ball(materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    """The glossy rainbow ball the hamster is holding."""
    ball = geom.ellipsoid(
        "rainbow ball",
        config.BALL_CENTER,
        (config.BALL_RADIUS, config.BALL_RADIUS, config.BALL_RADIUS),
        materials["rainbow"],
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
    """Afternoon window light into a bright, clean little room."""
    created: dict[str, bpy.types.Object] = {}
    # The key comes from above and to the left of the camera, warm and
    # fairly hard, so the hamster throws a readable shadow off to the
    # right and back. This is the light of the design sheet.
    created["key"] = _area(
        "warm key light",
        (-1.30, -1.70, 2.02),
        (0.05, -0.05, 0.85),
        300.0,
        0.45,
        (1.0, 0.86, 0.66),
    )
    # The window behind adds a cool separation on the right shoulder.
    created["window"] = _area(
        "cool window light",
        (1.30, 2.10, 1.95),
        (-0.10, 0.05, 0.80),
        170.0,
        1.60,
        (0.62, 0.76, 1.0),
    )
    # A low bounce off the floor, and very little frontal fill.
    created["bounce"] = _area(
        "floor bounce",
        (-0.20, 0.10, -0.04),
        (0.0, 0.10, 0.65),
        7.0,
        2.20,
        (1.0, 0.90, 0.78),
    )
    created["fill"] = _area(
        "gentle fill",
        (0.60, -1.90, 1.35),
        (0.0, 0.05, 0.80),
        16.0,
        2.60,
        (0.86, 0.90, 1.0),
    )
    created["catchlight"] = _area(
        "soft box catchlight",
        (-1.02, -1.48, 1.66),
        (0.10, -0.44, 1.20),
        26.0,
        0.22,
        (1.0, 0.95, 0.88),
    )
    return created


def setup_world() -> None:
    """A bright pale ambient, the light bouncing round a white room."""
    world = bpy.data.worlds.new("bright little room")
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.46, 0.54, 0.68, 1.0)
    background.inputs["Strength"].default_value = 0.07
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
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 8
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.blur_glossy = 0.1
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
    scene.view_settings.exposure = -0.25
    scene.view_settings.gamma = 1.0
    setup_compositor(scene)


def setup_compositor(scene: bpy.types.Scene) -> None:
    """A very restrained fog glow on the brightest highlights only."""
    scene.use_nodes = True
    tree = scene.node_tree
    tree.nodes.clear()
    layers = tree.nodes.new("CompositorNodeRLayers")
    layers.location = (-400, 0)
    glare = tree.nodes.new("CompositorNodeGlare")
    glare.location = (-100, 0)
    glare.glare_type = "FOG_GLOW"
    glare.quality = "HIGH"
    glare.threshold = 1.6
    glare.size = 7
    glare.mix = -0.90
    composite = tree.nodes.new("CompositorNodeComposite")
    composite.location = (200, 0)
    tree.links.new(layers.outputs["Image"], glare.inputs["Image"])
    tree.links.new(glare.outputs["Image"], composite.inputs["Image"])


def animate_states(
    created: dict[str, bpy.types.Object],
    ball: bpy.types.Object,
    ball_strength_socket,
) -> None:
    """Key the sleeping and wishing poses.

    Frame 30 is the sleeping pose: the eyes become a gentle arc drawn on
    the face where the open eye was, and the head tips down onto the ball.
    Frame 31 is the wishing pose: a wide open smile, both hands lifted
    towards the camera, and the ball set down on the floor.
    """
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = config.SLEEP_FRAME + 1
    scene.render.fps = 24

    sleep = config.SLEEP_FRAME
    wish = config.WISH_FRAME

    # The open eye is replaced by a stitched arc, not by a disc.
    for side in (-1, 1):
        eye = created[f"eye_{side}"]
        for frame, hidden in ((1, False), (sleep - 1, False), (sleep, True), (wish, False), (sleep + 2, False)):
            eye.hide_render = hidden
            eye.keyframe_insert("hide_render", frame=frame)
        geom.set_constant_interpolation(eye, "hide_render")

        arc = created[f"closed_eye_{side}"]
        for frame, hidden in ((1, True), (sleep - 1, True), (sleep, False), (wish, True), (sleep + 2, True)):
            arc.hide_render = hidden
            arc.keyframe_insert("hide_render", frame=frame)
        geom.set_constant_interpolation(arc, "hide_render")

    # The head settles down onto the ball while asleep.
    head = created["body"]
    base = tuple(head.rotation_euler)
    poses = {
        1: (0.0, 0.0, 0.0),
        sleep - 1: (0.0, 0.0, 0.0),
        sleep: (0.055, 0.0, 0.0),
        wish: (-0.030, 0.0, 0.0),
        sleep + 2: (0.0, 0.0, 0.0),
    }
    for frame, (tilt_x, tilt_y, tilt_z) in poses.items():
        head.rotation_euler = (base[0] + tilt_x, base[1] + tilt_y, base[2] + tilt_z)
        head.keyframe_insert("rotation_euler", frame=frame)

    # The ball is hugged, and for the wish it is set down on the floor.
    for frame, position in (
        (1, config.BALL_CENTER),
        (sleep - 1, config.BALL_CENTER),
        (sleep, (config.BALL_CENTER[0], config.BALL_CENTER[1] + 0.02, config.BALL_CENTER[2] - 0.015)),
        (wish, (-0.70, -0.885, config.BALL_RADIUS)),
        (sleep + 2, config.BALL_CENTER),
    ):
        spin = motion._ball_path(1.0)[1] if frame == wish else 0.0
        motion.apply_ball(frame, ball, position, spin)

    # The limbs are drawn from the shoulder to the palm at every frame, so
    # the forearm can never come away from the hand.
    for side in (-1, 1):
        for frame in (1, sleep - 1, sleep + 2):
            motion.apply_limb(frame, side, motion.HUG_PALM[side], motion.HUG_PALM_ROTATION, created)
        motion.apply_limb(
            sleep,
            side,
            (motion.HUG_PALM[side][0], motion.HUG_PALM[side][1] - 0.02, motion.HUG_PALM[side][2] + 0.012),
            motion.HUG_PALM_ROTATION,
            created,
        )
        wish_fingers = {}
        for index in range(3):
            wish_fingers[index] = motion.WISH_FINGER_OFFSET[(side, index)]
        motion.apply_limb(
            wish,
            side,
            motion.WISH_PALM[side],
            motion.WISH_PALM_ROTATION,
            created,
            wish_fingers,
        )

    # The mouth opens for the wish through the shape key on the mouth
    # shell, so the upper lip never moves.
    # The eyes and the body scale must be keyed on the main frames too,
    # otherwise the blink clip's constant extrapolation closes them.
    for frame in (1, sleep - 1, sleep, wish, sleep + 2):
        motion.apply_eyes(frame, created, 1.0)
        body = created["body"]
        body.scale = (1.0, 1.0, 1.0)
        body.keyframe_insert("scale", frame=frame)

    motion.apply_mouth(1, created, 0.0)
    motion.apply_mouth(sleep - 1, created, 0.0)
    motion.apply_mouth(sleep, created, 0.22)
    motion.apply_mouth(wish, created, 1.0)
    motion.apply_mouth(sleep + 2, created, 0.0)

    for frame, strength in ((1, 0.0), (sleep - 1, 0.0), (sleep, 0.0), (wish, 0.0), (sleep + 2, 0.0)):
        ball_strength_socket.default_value = strength
        ball_strength_socket.keyframe_insert("default_value", frame=frame)
