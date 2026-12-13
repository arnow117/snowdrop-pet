"""One-off patch: parenting, exclusions, eyes and the wish pose."""
p = 'snowlib/fur.py'
s = open(p).read()
s = s.replace(
"""    exclude_lambdas: Sequence[Callable[[np.ndarray], np.ndarray]] = (),
    variant: int = -1,""",
"""    exclude_lambdas: Sequence[Callable[[np.ndarray], np.ndarray]] = (),
    exclude_ellipsoids: Sequence[tuple[Sequence[float], Sequence[float]]] = (),
    variant: int = -1,""")
s = s.replace(
"""    points, normals = sample_surface(
        source, sample_count, seed, exclude_spheres, region_mask, exclude_lambdas
    )""",
"""    points, normals = sample_surface(
        source, sample_count, seed, exclude_spheres, region_mask, exclude_lambdas
    )
    if exclude_ellipsoids:
        keep = np.ones(len(points), dtype=bool)
        for centre, radii in exclude_ellipsoids:
            delta = points - np.asarray(centre, dtype=np.float64)
            distance = np.sum((delta / np.asarray(radii, dtype=np.float64)) ** 2, axis=1)
            keep &= distance > 1.0
        points, normals = points[keep], normals[keep]""")
open(p, 'w').write(s)

p = 'snowlib/character.py'
s = open(p).read()

# --- the fingers and the palm pad are parented without a second inverse ---
s = s.replace(
"""            palm_inverse = geom.local_matrix(palm).inverted()
            digit["rest_offset"] = tuple(palm_inverse @ digit.location)
            digit["rest_rotation"] = tuple(digit.rotation_euler)
            geom.parent_keep_world(digit, palm)""",
"""            # The finger is a child of the palm with its own local offset.
            # Parenting it again with a parent inverse would apply the
            # inverse twice and throw the finger off the hand.
            palm_inverse = geom.local_matrix(palm).inverted()
            digit["rest_offset"] = tuple(palm_inverse @ digit.location)
            digit["rest_rotation"] = tuple(digit.rotation_euler)
            digit.parent = palm
            digit.matrix_parent_inverse.identity()""")

# The front fingers sit at known world points on the front of the ball.
s = s.replace(
"""        for finger in range(3):
            # Each finger sits on the ball's own surface, so they follow the
            # curve instead of floating in front of it.
            direction = Vector(
                (
                    -side * math.sin(abs(finger_angles[finger])) * 0.9,
                    -math.cos(abs(finger_angles[finger])),
                    finger_angles[finger] * 0.55,
                )
            ).normalized()
            surface_point = Vector(config.BALL_CENTER) + Vector(
                (side * 0.150, 0.0, finger_heights[finger])
            )
            outward = (surface_point - Vector(config.BALL_CENTER)).normalized()
            finger_centre = Vector(config.BALL_CENTER) + outward * (
                config.BALL_RADIUS - 0.016
            )
            finger_centre += direction * 0.016
            digit = geom.ellipsoid(
                f"hamster finger {side} {finger}",
                tuple(finger_centre),
                (finger_lengths[finger], 0.030, 0.024),
                materials["skin_pink"],
                20,
                12,
            )
            digit.rotation_euler = (0.0, 0.0, -side * 0.30)""",
"""        for finger in range(3):
            # The finger pads sit at known points on the front of the ball,
            # so they are visible from the camera and really touch it.
            finger_centre = Vector(
                (
                    side * 0.202,
                    -0.822,
                    config.BALL_CENTER[2] + finger_heights[finger],
                )
            )
            digit = geom.ellipsoid(
                f"hamster finger {side} {finger}",
                tuple(finger_centre),
                (finger_lengths[finger], 0.028, 0.023),
                materials["skin_pink"],
                20,
                12,
            )
            digit.rotation_euler = (0.0, 0.0, -side * 1.70)""")

# The palm pad is a child of the palm too.
s = s.replace(
"""        pad = geom.ellipsoid(
            f"hamster palm pad {side}",
            (palm_centre.x, palm_centre.y - 0.030, palm_centre.z),
            (0.042, 0.026, 0.048),
            materials["skin_pink"],
            24,
            14,
        )
        geom.parent_keep_world(pad, palm)
        created[f"palm_pad_{side}"] = pad""",
"""        pad_centre = Vector((palm_centre.x, palm_centre.y - 0.030, palm_centre.z))
        pad = geom.ellipsoid(
            f"hamster palm pad {side}",
            tuple(pad_centre),
            (0.042, 0.024, 0.048),
            materials["skin_pink"],
            24,
            14,
        )
        pad_inverse = geom.local_matrix(palm).inverted()
        pad["rest_offset"] = tuple(pad_inverse @ pad_centre)
        pad.parent = palm
        pad.matrix_parent_inverse.identity()
        created[f"palm_pad_{side}"] = pad""")

# --- the face keeps its fur at the mouth corners and the chin -----------
s = s.replace(
"""    face_clear = [
        (tuple(nose_hit), 0.062),
        (tuple(mouth_centre_point), 0.090),
    ]""",
"""    face_clear = [
        (tuple(nose_hit), 0.056),
    ]
    # Small elliptical covers instead of one big ball, so the mouth corners
    # and the chin keep their fine pile.
    face_clear_ellipses = [
        ((0.069, -0.500, 1.061), (0.074, 0.052, 0.042)),
        ((-0.069, -0.500, 1.061), (0.074, 0.052, 0.042)),
        (tuple(mouth_centre_point), (0.093, 0.045, 0.032)),
    ]""")
s = s.replace(
"    exclude_spheres=face_clear + ear_clear + eye_clear,",
"    exclude_spheres=face_clear + ear_clear + eye_clear,\n    exclude_ellipsoids=face_clear_ellipses,")

# --- the smile opens forwards, not back into the fur ---------------------
s = s.replace(
"""        open_key.data[index].co = (
            vertex[0],
            vertex[1] + 0.012 * weight * across,
            vertex[2] - 0.055 * weight * across,
        )""",
"""        open_key.data[index].co = (
            vertex[0],
            vertex[1] - 0.010 * weight * across,
            vertex[2] - 0.055 * weight * across,
        )""")

# --- the feet settle onto the floor --------------------------------------
s = s.replace("(side * 0.330, -0.288, 0.062),", "(side * 0.330, -0.288, 0.056),")
s = s.replace("                0.046,\n            )", "                0.042,\n            )")
open(p, 'w').write(s)

# --- the stage keys the eyes and the body scale on the main frames -------
p = 'snowlib/stage.py'
s = open(p).read()
s = s.replace(
"""    motion.apply_mouth(1, created, 0.0)""",
"""    # The eyes and the body scale must be keyed on the main frames too,
    # otherwise the blink clip's constant extrapolation closes them.
    for frame in (1, sleep - 1, sleep, wish, sleep + 2):
        motion.apply_eyes(frame, created, 1.0)
        body = created["body"]
        body.scale = (1.0, 1.0, 1.0)
        body.keyframe_insert("scale", frame=frame)

    motion.apply_mouth(1, created, 0.0)""")
open(p, 'w').write(s)

# --- the wish pose reaches further out so the palm clears the arm -------
p = 'snowlib/motion.py'
s = open(p).read()
s = s.replace("WISH_PALM = {-1: (-0.198, -0.520, 0.905), 1: (0.198, -0.520, 0.905)}",
              "WISH_PALM = {-1: (-0.325, -0.754, 0.814), 1: (0.325, -0.754, 0.814)}")
s = s.replace("WISH_PALM_ROTATION = (-0.55, 0.0, 0.0)", "WISH_PALM_ROTATION = (0.0, 0.0, 0.0)")
s = s.replace(
"""        WISH_FINGER_OFFSET[(_side, _index)] = (
            (_side * abs(_dx), -0.040, _dz),
            (_side * _tilt, -math.pi / 2.0 + 0.22 - _index * 0.05, _side * _tilt * 0.8),
        )""",
"""        WISH_FINGER_OFFSET[(_side, _index)] = (
            (_side * abs(_dx), -0.036, _dz),
            (0.0, -math.pi / 2.0 + 0.22 - _index * 0.05, _side * _tilt * 0.8),
        )""")
open(p, 'w').write(s)
print("D8 patch applied")
