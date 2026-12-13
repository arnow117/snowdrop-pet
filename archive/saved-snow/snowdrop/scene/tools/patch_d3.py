"""One-off patch: a real curved mouth, deeper eyes, varied fingers."""
p = 'snowlib/geom.py'
s = open(p).read()
s = s.replace(
"""    bpy.context.view_layer.update()
    inverse = obj.matrix_world.inverted()""",
"""    if update:
        bpy.context.view_layer.update()
    inverse = obj.matrix_world.inverted()""")
s = s.replace(
"""def ray_surface(
    obj: bpy.types.Object,
    origin: Sequence[float],
    direction: Sequence[float],
) -> tuple[Vector | None, Vector | None]:""",
"""def refresh_depsgraph() -> None:
    \"\"\"Force a depsgraph evaluation before a batch of surface casts.\"\"\"
    bpy.context.view_layer.update()


def ray_surface(
    obj: bpy.types.Object,
    origin: Sequence[float],
    direction: Sequence[float],
    update: bool = True,
) -> tuple[Vector | None, Vector | None]:""")
open(p, 'w').write(s)

p = 'snowlib/character.py'
s = open(p).read()

# --- the mouth becomes a curved opening shell ---------------------------
old_start = s.index("    # --- mouth ---")
old_end = s.index("    # --- arms and hands ---")
new_mouth = '''    # --- mouth: a real curved opening ------------------------------------
    # The mouth is a shell that follows the face: a proud upper lip line,
    # a recessed dark cavity and a lower lip that tucks back in. The
    # corners turn up, which is what makes it read as a smile.
    corner_x = 0.108
    t_values = np.linspace(-1.0, 1.0, 25)
    s_values = np.linspace(0.0, 1.0, 9)

    def _mouth_z_top(t: float) -> float:
        return 1.022 + 0.023 * t * t + 0.012 * math.exp(-((t / 0.22) ** 2))

    def _mouth_z_bottom(t: float) -> float:
        return 0.987 + 0.058 * t * t

    geom.refresh_depsgraph()
    columns = []
    for t in t_values:
        x = corner_x * float(t)
        z_top = _mouth_z_top(float(t))
        z_bottom = _mouth_z_bottom(float(t))
        top_hit, _ = geom.ray_surface(body, (x, -2.2, z_top), (0.0, 1.0, 0.0), update=False)
        bottom_hit, _ = geom.ray_surface(body, (x, -2.2, z_bottom), (0.0, 1.0, 0.0), update=False)
        if top_hit is None or bottom_hit is None:
            raise RuntimeError("could not trace the mouth onto the face")
        columns.append((x, z_top, z_bottom, top_hit.y, bottom_hit.y))

    verts: list[tuple[float, float, float]] = []
    faces: list[tuple[int, ...]] = []
    tongue_faces: list[int] = []
    rows_count = len(s_values)
    for ci, (x, z_top, z_bottom, y_top, y_bottom) in enumerate(columns):
        t = float(t_values[ci])
        reach = 0.016 * (1.0 - 0.72 * abs(t) ** 3)
        for si, s in enumerate(s_values):
            z = z_top + (z_bottom - z_top) * float(s)
            y_surface = y_top + (y_bottom - y_top) * float(s)
            forward = reach * (1.0 - 0.80 * float(s) ** 0.5)
            verts.append((x, y_surface - forward, z))
    for ci in range(len(columns) - 1):
        for si in range(rows_count - 1):
            a = ci * rows_count + si
            b = (ci + 1) * rows_count + si
            faces.append((a, b, b + 1, a + 1))
            if si >= rows_count - 3 and abs(float(t_values[ci])) < 0.45:
                tongue_faces.append(len(faces) - 1)
    mouth = geom.mesh_object("hamster mouth", verts, faces, materials["mouth"], True)
    mouth.data.materials.append(materials["tongue"])
    for index in tongue_faces:
        mouth.data.polygons[index].material_index = 1
    created["mouth_interior"] = mouth

    # The wishing pose opens the mouth by dropping the lower edge, while the
    # upper lip stays exactly where it is.
    mouth.shape_key_add(name="Basis")
    open_key = mouth.shape_key_add(name="Open")
    for index, vertex in enumerate(verts):
        ci, si = divmod(index, rows_count)
        x, _, _, _, _ = columns[ci]
        s = float(s_values[si])
        weight = s ** 1.4
        across = max(0.0, 1.0 - (x / corner_x) ** 2)
        open_key.data[index].co = (
            vertex[0],
            vertex[1] + 0.012 * weight * across,
            vertex[2] - 0.055 * weight * across,
        )
    created["mouth_open_key"] = open_key

    # The two cream muzzle pads press down on the upper lip.
    for side in (-1, 1):
        pad = geom.ellipsoid(
            f"hamster muzzle pad {side}",
            (side * 0.069, -0.500, 1.061),
            (0.080, 0.068, 0.046),
            materials["skin_cream"],
            28,
            16,
        )
        created[f"muzzle_pad_{side}"] = pad
        pad_fur = fur.build_fur(
            f"hamster muzzle pad fuzz {side}",
            pad,
            materials["fur_cream"],
            1400,
            0.009,
            seed=171 + side,
            flow=(0.0, 0.0, -1.0),
            flow_strength=0.5,
            thickness=0.55,
        )
        geom.parent_keep_world(pad_fur, pad)

'''
s = s[:old_start] + new_mouth + s[old_end:]

# --- the nose regains its roundness and gets plumper -------------------
s = s.replace(
"""                    nose_centre.y - 0.012,
                    nose_centre.z + height,""",
"""                    nose_centre.y - 0.012 + radius * math.sin(angle) * 0.66,
                    nose_centre.z + height,""")
s = s.replace(
"""    nose_ring_radii = (0.014, 0.030, 0.047)
    nose_ring_heights = (-0.026, -0.004, 0.016)
    segments = 16""",
"""    nose_ring_radii = (0.016, 0.033, 0.053)
    nose_ring_heights = (-0.028, -0.006, 0.012, 0.026)
    segments = 24""")
s = s.replace(
"""    for ring in range(2):""",
"""    for ring in range(len(nose_ring_radii) - 1):""")
s = s.replace(
"""    faces.append(tuple(range(segments - 1, -1, -1)))
    top = len(verts)
    verts.append((nose_centre.x, nose_centre.y - 0.004, nose_centre.z + 0.024))
    last = 2 * segments""",
"""    faces.append(tuple(range(segments - 1, -1, -1)))
    top = len(verts)
    verts.append((nose_centre.x, nose_centre.y - 0.002, nose_centre.z + 0.034))
    last = (len(nose_ring_radii) - 1) * segments""")

# --- the eye: deeper black, slightly taller than wide ------------------
s = s.replace("            (0.046, 0.047, 0.042),", "            (0.046, 0.045, 0.050),")
s = s.replace("_bump((0.205, -0.420, 1.200), (0.088, 0.080, 0.070), -0.009),",
              "_bump((0.205, -0.420, 1.200), (0.088, 0.080, 0.070), -0.004),")
s = s.replace("_bump((0.205, -0.400, 1.268), (0.100, 0.075, 0.052), 0.009),",
              "_bump((0.205, -0.400, 1.268), (0.100, 0.075, 0.052), 0.006),")
s = s.replace("_bump((-0.205, -0.420, 1.200), (0.088, 0.080, 0.070), -0.009),",
              "_bump((-0.205, -0.420, 1.200), (0.088, 0.080, 0.070), -0.004),")
s = s.replace("_bump((-0.205, -0.400, 1.268), (0.100, 0.075, 0.052), 0.009),",
              "_bump((-0.205, -0.400, 1.268), (0.100, 0.075, 0.052), 0.006),")

# --- the fingers vary and hug the ball --------------------------------
s = s.replace(
"""        for finger in range(3):
            finger_centre = Vector(
                (
                    side * 0.202,
                    -0.822,
                    config.BALL_CENTER[2] + (-0.041, 0.0, 0.041)[finger],
                )
            )
            digit = geom.ellipsoid(
                f"hamster finger {side} {finger}",
                tuple(finger_centre),
                (0.043, 0.032, 0.026),
                materials["skin_pink"],
                20,
                12,
            )
            digit.rotation_euler = (0.0, 0.0, -side * 0.30)""",
"""        finger_heights = (-0.041, 0.0, 0.041)
        finger_lengths = (0.041, 0.047, 0.043)
        finger_angles = (-0.38, -0.30, -0.22)
        for finger in range(3):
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
            digit.rotation_euler = (0.0, 0.0, -side * 0.30)""")

# --- the feet tuck in a little ----------------------------------------
s = s.replace("(side * 0.354, -0.285, 0.062),", "(side * 0.330, -0.288, 0.062),")
s = s.replace("side * 0.354 + side * math.sin(angle) * 0.088,", "side * 0.330 + side * math.sin(angle) * 0.086,")

# --- the tongue is gone as an object; the mouth carries it --------------
s = s.replace('        "tongue": mats.plush_material("tongue", (0.720, 0.270, 0.300), roughness=0.45),',
              '        "tongue": mats.principled("tongue", (0.230, 0.038, 0.048), 0.55),')
s = s.replace('        "nose", "mouth_interior", "tongue", "curl",', '        "nose", "mouth_interior", "curl",')
open(p, 'w').write(s)
print("D3 patch applied")
