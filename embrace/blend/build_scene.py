"""Build the embrace scene into a .blend.

Run with:
    Blender -b -t 6 --python-exit-code 1 --python build_scene.py -- \
        [--fur-scale 1.0] [--out snow.blend] [--no-fur]

The build reads the reference plates, splices the torso into the neutral
plate to make the body atlas, finds the eyes on that atlas, and builds a
real squirrel around them.  Everything it measures is printed, so the
alignment against the plate can be checked without opening the file.
"""

from __future__ import annotations

import json
import os
import sys
import time

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from snowlib import (  # noqa: E402
    camera as camera_math,
    character,
    config,
    fur,
    geom,
    materials,
    plates,
    rig,
    stage,
)


def parse_arguments() -> dict[str, object]:
    arguments = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    options: dict[str, object] = {
        "fur_scale": 1.0,
        "out": os.path.join(HERE, "snow.blend"),
        "fur": True,
    }
    index = 0
    while index < len(arguments):
        token = arguments[index]
        if token == "--fur-scale" and index + 1 < len(arguments):
            options["fur_scale"] = float(arguments[index + 1])
            index += 2
        elif token == "--out" and index + 1 < len(arguments):
            options["out"] = arguments[index + 1]
            index += 2
        elif token == "--no-fur":
            options["fur"] = False
            index += 1
        else:
            index += 1
    return options


def colour_sampler_for(
    atlas: np.ndarray,
    plate_camera,
    blue_default: tuple[float, float, float],
    cream_default: tuple[float, float, float],
):
    """Read a strand's colour off the reference atlas at its own root."""
    return plates.colour_sampler(atlas, plate_camera, cream_default)


def main() -> None:
    started = time.time()
    options = parse_arguments()
    os.makedirs(config.GENERATED_DIR, exist_ok=True)
    os.makedirs(config.ASSETS_DIR, exist_ok=True)

    geom.reset_scene()
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 2
    scene.render.fps = 24
    # The frame has to be square and the right size before anything is
    # projected through the camera: at Blender's default of 1920 x 1080
    # the projection is squashed, and the plate arrives with a second pair
    # of feet and a window burnt into the chest.
    scene.render.resolution_x = config.RENDER_SIZE
    scene.render.resolution_y = config.RENDER_SIZE
    scene.render.resolution_percentage = 100

    plate_camera = camera_math.PlateCamera(
        config.CAMERA_POSITION,
        config.CAMERA_LOOK_AT,
        config.CAMERA_LENS,
        config.CAMERA_SENSOR,
        config.RENDER_SIZE,
    )
    blender_camera = stage.build_camera(plate_camera)

    # --- the plates --------------------------------------------------------
    neutral = plates.load_plate(config.PLATE_NEUTRAL)
    torso = plates.load_plate(config.PLATE_TORSO)
    room_plate = plates.load_plate(config.PLATE_ROOM)

    # --- the eyes ----------------------------------------------------------
    # The eyes are found on the neutral plate, which is where the face is.
    blobs = plates.find_dark_blobs(neutral, config.EYE_SEARCH_REGION, threshold=0.34)
    print("DARK BLOBS", json.dumps(blobs[:6]), flush=True)
    eye_hits = plates.pick_eyes(blobs)
    if len(eye_hits) != 2:
        print("EYES NOT FOUND, using the fallback positions", flush=True)
        eye_hits = [
            {"u": 0.4185, "v": 1.0 - 0.5649, "radius": 0.022},
            {"u": 0.5815, "v": 1.0 - 0.5649, "radius": 0.022},
        ]
    print("EYE HITS", json.dumps(eye_hits), flush=True)

    # --- the atlas ---------------------------------------------------------
    atlas = plates.build_atlas(
        neutral, torso, config.ATLAS_BLEND_LOW, config.ATLAS_BLEND_HIGH
    )
    # The painted eyes have to go: the model carries a real bead over the
    # same place, and two eyes on one face is worse than a soft patch.  The
    # patch is kept tight round the painted eye, so the fur that grows
    # right up to the bead covers what is left of it.
    eye_mask = np.zeros(atlas.shape[:2], dtype=bool)
    for hit in eye_hits:
        eye_mask |= plates.disc_mask(
            atlas.shape[:2], (hit["u"], hit["v"]), hit["radius"] * 1.05
        )
    atlas = plates.inpaint(atlas, eye_mask)
    atlas_path = os.path.join(config.GENERATED_DIR, "atlas.png")
    plates.save_plate(atlas_path, atlas)

    # --- what the plates say ----------------------------------------------
    neutral_mask = plates.silhouette(neutral, room_plate)
    torso_mask = plates.silhouette(torso, room_plate)
    report: dict[str, object] = {
        "plate_size": [int(neutral.shape[1]), int(neutral.shape[0])],
        "neutral_bounds": plates.bounding_box(neutral_mask),
        "torso_bounds": plates.bounding_box(torso_mask),
        "neutral_changed_pixels": float(neutral_mask.mean()),
        "torso_changed_pixels": float(torso_mask.mean()),
        "eyes": eye_hits,
    }
    print("PLATE REPORT", json.dumps(report), flush=True)

    palette = plates.palette_samples(neutral, torso)
    print("PLATE PALETTE", json.dumps(palette), flush=True)

    # --- the ball's stripes ------------------------------------------------
    ball_texture_path = os.path.join(config.GENERATED_DIR, "ball_stripes.png")
    plates.build_ball_texture(
        ball_texture_path,
        config.BALL_PALETTE,
        config.BALL_BAND_DIRECTION,
        config.BALL_BAND_SCALE,
        config.BALL_BAND_OFFSET,
        config.BALL_TEXTURE_SIZE,
    )

    # --- images for the shaders -------------------------------------------
    atlas_image = bpy.data.images.load(atlas_path)
    atlas_image.colorspace_settings.name = "sRGB"
    neutral_image = bpy.data.images.load(config.PLATE_NEUTRAL)
    neutral_image.colorspace_settings.name = "sRGB"
    room_image = bpy.data.images.load(config.PLATE_ROOM)
    room_image.colorspace_settings.name = "sRGB"
    ball_image = bpy.data.images.load(ball_texture_path)
    ball_image.colorspace_settings.name = "sRGB"

    # --- materials ----------------------------------------------------------
    def linear(name: str, fallback: tuple[float, float, float]) -> tuple[float, float, float]:
        values = plates.srgb_to_linear(np.asarray(palette.get(name, fallback)))
        return tuple(float(value) for value in values.tolist())

    blue = linear("blue", config.BLUE_DEFAULT)
    cream = linear("cream", config.CREAM_DEFAULT)
    pink = linear("pink", config.PINK_DEFAULT)
    material_table = character.character_materials(atlas_image, blue, cream, pink)
    # The arms are photographed from the neutral plate itself, because the
    # atlas has the paws painted over the belly.
    material_table["skin_neutral"] = materials.photo_skin_material(
        "squirrel arm skin", neutral_image, blue, cream
    )
    material_table["ball"] = materials.ball_material("rainbow ball", ball_image)
    material_table["floor"] = materials.principled("shadow catcher", (0.8, 0.8, 0.8), roughness=0.5)

    # --- the character ------------------------------------------------------
    created = character.build(material_table, plate_camera, eye_hits)
    body = created["body"]

    # --- the coat -----------------------------------------------------------
    sampler = colour_sampler_for(atlas, plate_camera, blue, cream)
    eye_exclusions = []
    for side in (-1, 1):
        centre = created.get(f"eye_centre_{side}")
        radius = created.get(f"eye_radius_{side}", config.EYE_RADIUS)
        if centre is not None:
            # Only just clear of the bead, so the fur still grows right up
            # to the edge of the eye instead of leaving a bald ring.
            eye_exclusions.append((tuple(centre), radius * 1.08))
    # The middle of the face stays clear of fur, so the painted nose and
    # mouth are not buried under a pile of hair.
    face_exclusions = [
        ((0.0, -0.360, config.NOSE_Z), 0.100),
        ((0.0, -0.360, config.MOUTH_Z), 0.092),
    ]
    face_ellipsoids = [
        ((0.0, -0.330, 1.060), (0.105, 0.085, 0.080)),
    ]

    fur_objects: dict[str, object] = {}
    if options["fur"]:
        scale = float(options["fur_scale"])
        body_fur = fur.build_fur(
            "squirrel body fur",
            body,
            material_table["fur"],
            int(config.BODY_FUR_COUNT * scale),
            config.FUR_BODY_LENGTH,
            seed=11,
            flow=(0.0, 0.0, -1.0),
            flow_center=(0.0, 0.0, 0.55),
            flow_outward=0.62,
            flow_strength=0.74,
            noise_scale=3.1,
            noise_strength=0.28,
            exclude_spheres=eye_exclusions + face_exclusions,
            exclude_ellipsoids=face_ellipsoids,
            colour_sampler=sampler,
        )
        geom.parent_keep_world(body_fur, body)
        fur_objects["body_fur"] = body_fur

        guard_fur = fur.build_guard_hair(
            "squirrel guard hair",
            body,
            material_table["fur"],
            int(config.GUARD_FUR_COUNT * scale),
            config.FUR_GUARD_LENGTH,
            seed=23,
            flow=(0.0, 0.0, -1.0),
            flow_center=(0.0, 0.0, 0.55),
            flow_outward=0.62,
            flow_strength=0.72,
            noise_scale=3.1,
            noise_strength=0.30,
            exclude_spheres=eye_exclusions + face_exclusions,
            exclude_ellipsoids=face_ellipsoids,
            colour_sampler=sampler,
        )
        geom.parent_keep_world(guard_fur, body)
        fur_objects["guard_fur"] = guard_fur

        for side in (-1, 1):
            arm_fur = fur.build_fur(
                f"squirrel arm fur {side}",
                created[f"arm_{side}"],
                material_table["fur"],
                int(6000 * scale),
                config.FUR_BODY_LENGTH * 0.92,
                seed=151 + side,
                flow=(0.0, 0.0, -1.0),
                flow_center=(config.SHOULDER[side][0], -0.45, 0.70),
                flow_outward=0.50,
                flow_strength=0.68,
                # The arm's own pile is the cream of the belly, not a
                # sample of whatever the arm is in front of.
                colour_override=(cream[0], cream[1], cream[2], 1.0),
            )
            geom.parent_keep_world(arm_fur, created[f"arm_{side}"])
            fur_objects[f"arm_fur_{side}"] = arm_fur

            ear_fur = fur.build_fur(
                f"squirrel ear fur {side}",
                created[f"ear_{side}"],
                material_table["fur"],
                int(3200 * scale),
                config.FUR_BODY_LENGTH * 0.80,
                seed=161 + side,
                flow=(0.0, 0.0, -1.0),
                flow_center=(config.EAR_X * side, 0.0, config.EAR_Z),
                flow_outward=0.55,
                flow_strength=0.60,
                # The ear sits in front of the window frame in the plate,
                # so its coat is a flat cream rather than a sample of
                # whatever the window happens to be behind it.
                colour_override=(cream[0], cream[1], cream[2], 1.0),
            )
            geom.parent_keep_world(ear_fur, created[f"ear_{side}"])
            fur_objects[f"ear_fur_{side}"] = ear_fur

        curl_fur = fur.build_curl(
            "squirrel curl fur",
            created["curl"],
            material_table["fur_blue"],
            int(4200 * scale),
            0.016,
            seed=211,
            colour_sampler=sampler,
        )
        geom.parent_keep_world(curl_fur, created["curl"])
        fur_objects["curl_fur"] = curl_fur

    # --- the photographic projection ---------------------------------------
    bpy.context.view_layer.update()
    geom.camera_projected_uv(body, blender_camera, scene)
    for side in (-1, 1):
        geom.camera_projected_uv(created[f"ear_{side}"], blender_camera, scene)
        geom.camera_projected_uv(created[f"inner_ear_{side}"], blender_camera, scene)

    # The arms are photographed from the neutral plate, but only the clean
    # blue and white pile is used, so the arm's own projection is squeezed
    # into that patch: the paw would otherwise be painted onto the arm.
    rig.place_limbs(created, config.BALL_CENTER, config.BALL_RADIUS, "neutral")
    bpy.context.view_layer.update()
    for side in (-1, 1):
        arm = created[f"arm_{side}"]
        geom.camera_projected_uv(arm, blender_camera, scene)
        u0, v_top0, u1, v_top1 = (
            config.ARM_UV_BOX_LEFT if side < 0 else config.ARM_UV_BOX_RIGHT
        )
        geom.remap_uv_into_box(arm, (u0, 1.0 - v_top1, u1, 1.0 - v_top0))

    # --- the ball -----------------------------------------------------------
    ball = stage.build_ball(material_table)
    geom.spherical_uv(ball)

    # --- the poses ----------------------------------------------------------
    head_rig = rig.build_head_rig(created)
    rotation = rig.tilt_matrix(config.HEAD_TILT_ANGLE, config.HEAD_TILT_PITCH)
    rig.add_tilt_shape_key(body, rotation)

    # A coat of hair has no shape keys, so the tilted coat is a second copy
    # of the same strands with their points moved, and the two copies take
    # turns being visible.  The ear and the arm coats follow their own
    # parts and need no copy at all.
    for name in ("body_fur", "guard_fur"):
        if name not in fur_objects:
            continue
        copy = rig.duplicate_curve_tilted(fur_objects[name], rotation)
        fur_objects[f"{name}_tilted"] = copy
    for name, obj in fur_objects.items():
        if name in ("body_fur", "guard_fur"):
            rig.key_visibility(
                obj, [(config.FRAME_NEUTRAL, False), (config.FRAME_TILT, True)]
            )
        elif name.endswith("_tilted"):
            rig.key_visibility(
                obj, [(config.FRAME_NEUTRAL, True), (config.FRAME_TILT, False)]
            )

    rig.key_pose(created, head_rig, ball, config.FRAME_NEUTRAL, "neutral")
    rig.key_pose(created, head_rig, ball, config.FRAME_TILT, "tilt")

    for obj in [body, ball] + list(fur_objects.values()):
        if obj.type == "MESH" and obj.data.shape_keys is not None:
            keys = obj.data.shape_keys.key_blocks
            for key in keys:
                if key.name == "Tilt":
                    rig.key_shape_key(key, [(config.FRAME_NEUTRAL, 0.0), (config.FRAME_TILT, 1.0)])

    # --- the room -----------------------------------------------------------
    floor = stage.build_shadow_catcher(material_table)
    stage.build_lights()
    stage.setup_world()
    stage.setup_render(samples=config.SAMPLES_PREVIEW, resolution=config.PREVIEW_SIZE)
    stage.setup_compositor(room_image)

    bpy.context.scene.frame_set(config.FRAME_NEUTRAL)
    bpy.context.view_layer.update()

    # --- save ---------------------------------------------------------------
    output = str(options["out"])
    if not os.path.isabs(output):
        output = os.path.join(HERE, output)
    # Pack the plates into the file, so the .blend stands on its own and
    # can be opened and rebuilt anywhere.
    try:
        bpy.ops.file.pack_all()
    except RuntimeError as error:
        print("PACK ALL FAILED:", error, flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=output)

    report["output"] = output
    report["objects"] = len(bpy.data.objects)
    report["body_vertices"] = len(body.data.vertices)
    report["seconds"] = round(time.time() - started, 1)
    with open(os.path.join(config.GENERATED_DIR, "build_report.json"), "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, sort_keys=True)
    print("BUILD REPORT", json.dumps(report), flush=True)
    print("BUILD COMPLETE", flush=True)


if __name__ == "__main__":
    main()
