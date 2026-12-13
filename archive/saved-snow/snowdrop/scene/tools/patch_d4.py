"""One-off patch: wish pose, belly, toes, palm pad, motion wiring."""
p = 'snowlib/character.py'
s = open(p).read()

# --- the belly keeps its fur even when the ball is set down --------------
s = s.replace(
"    exclude_spheres=face_clear + ear_clear + eye_clear + [(config.BALL_CENTER, 0.230)],",
"    exclude_spheres=face_clear + ear_clear + eye_clear,")
s = s.replace(
"    exclude_spheres=face_clear + ear_clear + eye_clear + [(config.BALL_CENTER, 0.235)],",
"    exclude_spheres=face_clear + ear_clear + eye_clear,")

# --- the fingers keep their rest pose in the palm's own frame ------------
s = s.replace(
"""            digit.rotation_euler = (0.0, 0.0, -side * 0.30)
            geom.parent_keep_world(digit, palm)
            created[f"finger_{side}_{finger}"] = digit""",
"""            digit.rotation_euler = (0.0, 0.0, -side * 0.30)
            # Remember the grip in the palm's own frame, so the paw can be
            # reposed later without the fingers leaving the hand.
            palm_inverse = geom.local_matrix(palm).inverted()
            digit["rest_offset"] = tuple(palm_inverse @ digit.location)
            digit["rest_rotation"] = tuple(digit.rotation_euler)
            geom.parent_keep_world(digit, palm)
            created[f"finger_{side}_{finger}"] = digit
        # A soft pink pad on the palm, so the paw reads as a paw and not a
        # closed fist.
        pad = geom.ellipsoid(
            f"hamster palm pad {side}",
            (hand_position[0], hand_position[1] - 0.030, hand_position[2]),
            (0.042, 0.026, 0.048),
            materials["skin_pink"],
            24,
            14,
        )
        geom.parent_keep_world(pad, palm)
        created[f"palm_pad_{side}"] = pad""")

# --- the toes sit proud of the front of the foot ------------------------
s = s.replace(
"""            position = (
                side * 0.330 + side * math.sin(angle) * 0.086,
                -0.450 + abs(math.sin(angle)) * 0.020 + (0.022 if toe % 2 else 0.0),
                0.052,
            )
            geom.ellipsoid(
                f"hamster toe {side} {toe}",
                position,
                (0.040, 0.055, 0.045),
                materials["skin_pink"],
                20,
                12,
            )""",
"""            position = (
                side * 0.330 + side * math.sin(angle) * 0.086,
                -0.470 + abs(math.sin(angle)) * 0.022 + (0.024 if toe % 2 else 0.0),
                0.046,
            )
            digit = geom.ellipsoid(
                f"hamster toe {side} {toe}",
                position,
                (0.040, 0.052, 0.042),
                materials["skin_pink"],
                20,
                12,
            )
            created[f"toe_{side}_{toe}"] = digit""")

s = s.replace(
"""            f"ear_{side}", f"inner_ear_{side}", f"eye_{side}",
            f"closed_eye_{side}", f"foot_{side}",
        ):
            geom.parent_keep_world(created[name], body)""",
"""            f"ear_{side}", f"inner_ear_{side}", f"eye_{side}",
            f"closed_eye_{side}", f"foot_{side}", f"palm_pad_{side}",
        ):
            geom.parent_keep_world(created[name], body)
        for toe in range(3):
            geom.parent_keep_world(created[f"toe_{side}_{toe}"], created[f"foot_{side}"])""")
open(p, 'w').write(s)

# --- the stage uses the shared pose helpers -------------------------------
p = 'snowlib/stage.py'
s = open(p).read()
s = s.replace("from . import character, config, geom, mats",
              "from . import character, config, geom, mats, motion")
s = s.replace(
"""    # The hands lift towards the camera for the wish.
    for side in (-1, 1):
        hand = created[f"hand_{side}"]
        base_hand = tuple(hand.location)
        for frame, position in (
            (1, base_hand),
            (sleep - 1, base_hand),
            (sleep, (base_hand[0], base_hand[1] - 0.02, base_hand[2] + 0.01)),
            (wish, (side * 0.245, -0.820, 0.860)),
            (sleep + 2, base_hand),
        ):
            hand.location = position
            hand.keyframe_insert("location", frame=frame)
        arm = created[f"arm_{side}"]
        base_arm = tuple(arm.location)
        for frame, position in (
            (1, base_arm),
            (sleep - 1, base_arm),
            (sleep, (base_arm[0], base_arm[1], base_arm[2])),
            (wish, (side * 0.455, -0.300, 0.680)),
            (sleep + 2, base_arm),
        ):
            arm.location = position
            arm.keyframe_insert("location", frame=frame)""",
"""    # The limbs are drawn from the shoulder to the palm at every frame, so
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
            wish_fingers[index] = motion.WISH_FINGER_OFFSET[side]
        motion.apply_limb(
            wish,
            side,
            motion.WISH_PALM[side],
            motion.WISH_PALM_ROTATION,
            created,
            wish_fingers,
        )""")

# The ball is set down on the floor to the left, clear of the bed.
s = s.replace(
"""        (wish, (-0.66, -0.30, config.BALL_RADIUS)),""",
"""        (wish, (-0.70, -0.885, config.BALL_RADIUS)),""")

# The mouth opens for the wish and the head looks down at the ball.
s = s.replace(
"""    for frame, strength in ((1, 0.0), (sleep - 1, 0.0), (sleep, 0.0), (wish, 0.35), (sleep + 2, 0.0)):""",
"""    motion.apply_mouth(1, created, 0.0)
    motion.apply_mouth(sleep - 1, created, 0.0)
    motion.apply_mouth(sleep, created, 0.22)
    motion.apply_mouth(wish, created, 1.0)
    motion.apply_mouth(sleep + 2, created, 0.0)

    for frame, strength in ((1, 0.0), (sleep - 1, 0.0), (sleep, 0.0), (wish, 0.35), (sleep + 2, 0.0)):""")
open(p, 'w').write(s)

# --- the project opens on the front view --------------------------------
p = 'build_scene.py'
s = open(p).read()
s = s.replace("    bpy.context.scene.frame_set(config.SLEEP_FRAME + 1)",
              "    bpy.context.scene.frame_set(config.FRAME_OFFSET + config.FRONT_INDEX)")
open(p, 'w').write(s)
print("D4 patch applied")
