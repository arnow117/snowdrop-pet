"""One-off patch for the D1 side profile review."""
import re

p = 'snowlib/character.py'
s = open(p).read()

# --- the profile: a defined jaw and an inverted trapezoid pear face -------
s = s.replace(
"""RINGS: list[tuple[float, float, float, float]] = [
    (0.000, 0.420, 0.340, 0.000),
    (0.045, 0.500, 0.395, -0.010),
    (0.150, 0.575, 0.443, -0.015),
    (0.300, 0.638, 0.482, -0.015),
    (0.450, 0.656, 0.495, -0.015),
    (0.600, 0.640, 0.486, -0.020),
    (0.720, 0.602, 0.462, -0.028),
    (0.820, 0.548, 0.432, -0.040),
    (0.900, 0.536, 0.428, -0.058),
    (1.000, 0.580, 0.446, -0.072),
    (1.100, 0.578, 0.443, -0.082),
    (1.200, 0.530, 0.420, -0.090),
    (1.300, 0.505, 0.400, -0.088),
    (1.400, 0.482, 0.380, -0.080),
    (1.470, 0.440, 0.345, -0.066),
    (1.525, 0.360, 0.282, -0.052),
    (1.565, 0.215, 0.170, -0.040),
    (1.580, 0.090, 0.072, -0.034),
]""",
"""RINGS: list[tuple[float, float, float, float]] = [
    (0.000, 0.420, 0.340, 0.000),
    (0.045, 0.500, 0.395, -0.010),
    (0.150, 0.575, 0.443, -0.015),
    (0.300, 0.638, 0.482, -0.015),
    (0.450, 0.656, 0.495, -0.015),
    (0.600, 0.630, 0.478, -0.020),
    (0.700, 0.594, 0.440, -0.026),
    (0.775, 0.540, 0.394, -0.010),
    (0.810, 0.487, 0.354, -0.005),
    (0.838, 0.444, 0.339, -0.020),
    (0.857, 0.485, 0.410, -0.075),
    (0.890, 0.555, 0.440, -0.105),
    (0.953, 0.586, 0.450, -0.100),
    (1.025, 0.595, 0.450, -0.083),
    (1.130, 0.562, 0.440, -0.080),
    (1.200, 0.502, 0.419, -0.090),
    (1.300, 0.435, 0.380, -0.085),
    (1.385, 0.373, 0.345, -0.075),
    (1.460, 0.296, 0.280, -0.060),
    (1.520, 0.215, 0.182, -0.050),
    (1.560, 0.110, 0.090, -0.040),
    (1.580, 0.050, 0.042, -0.034),
]""")

# --- the eye bead sits proud enough to show its full width ---------------
s = s.replace("        centre = location - normal * 0.021", "        centre = location - normal * 0.010")
s = s.replace("            (0.044, 0.048, 0.038),", "            (0.046, 0.047, 0.042),")

# --- the ears move forward and down so their root is visible -------------
s = s.replace(
"""            (config.EAR_X * side, 0.010, config.EAR_Z),""",
"""            (config.EAR_X * side, -0.070, 1.448),""")
s = s.replace(
"""            (config.EAR_X * side - 0.010 * side, -0.040, config.EAR_Z + 0.005),""",
"""            (config.EAR_X * side - 0.014 * side, -0.112, 1.452),""")

# --- the feet sit wider apart and the toes stagger -----------------------
s = s.replace(
"""            (side * 0.255, -0.300, 0.062),
            (0.140, 0.185, 0.062),""",
"""            (side * 0.354, -0.285, 0.062),
            (0.148, 0.192, 0.062),""")
s = s.replace(
"""            position = (
                side * 0.255 + side * math.sin(angle) * 0.085,
                -0.455 + abs(math.sin(angle)) * 0.018,
                0.052,
            )""",
"""            position = (
                side * 0.354 + side * math.sin(angle) * 0.088,
                -0.450 + abs(math.sin(angle)) * 0.020 + (0.022 if toe % 2 else 0.0),
                0.052,
            )""")

# --- the fingers press into the ball -------------------------------------
s = s.replace(
"""                    side * 0.202,
                    -0.825,""",
"""                    side * 0.202,
                    -0.822,""")
s = s.replace(
"""                (0.043, 0.030, 0.026),
                materials["skin_pink"],""",
"""                (0.043, 0.032, 0.026),
                materials["skin_pink"],""")
s = s.replace("            digit.rotation_euler = (0.0, 0.0, side * 0.25)",
              "            digit.rotation_euler = (0.0, 0.0, -side * 0.30)")

# --- the cheek and belly fur combs down the form -------------------------
s = s.replace("""        flow_center=(0.0, 0.0, 0.55),
        flow_outward=0.55,
        flow_strength=0.72,""",
"""        flow_center=(0.0, 0.0, 0.52),
        flow_outward=0.68,
        flow_strength=0.78,""")

open(p, 'w').write(s)

p = 'snowlib/stage.py'
s = open(p).read()
s = s.replace("""    lip = created["lip"]
    base_interior = tuple(interior.location)
    base_scale = tuple(interior.scale)
    base_tongue = tuple(tongue.location)
    base_lip = tuple(lip.location)""",
"""    base_interior = tuple(interior.location)
    base_scale = tuple(interior.scale)
    base_tongue = tuple(tongue.location)""")
s = s.replace("""        lip.location = (base_lip[0], base_lip[1], base_lip[2] + 0.018 * (factor - 1.0))
        lip.keyframe_insert("location", frame=frame)
""", "")
open(p, 'w').write(s)

p = 'snowlib/diorama.py'
s = open(p).read()
s = s.replace('WALL: mats.principled("room wall", (0.775, 0.810, 0.850), 0.88),',
              'WALL: mats.principled("room wall", (0.615, 0.645, 0.680), 0.90),')
s = s.replace('FLOOR: mats.principled("room floor", (0.860, 0.865, 0.875), 0.72),',
              'FLOOR: mats.principled("room floor", (0.700, 0.705, 0.715), 0.74),')
s = s.replace('CREAM: mats.principled("cream white", (0.935, 0.930, 0.910), 0.70),',
              'CREAM: mats.principled("cream white", (0.820, 0.812, 0.790), 0.72),')
open(p, 'w').write(s)

p = 'snowlib/stage.py'
s = open(p).read()
s = s.replace("""    created["key"] = _area(
        "warm key light",
        (-1.85, -2.10, 2.30),
        (0.05, -0.05, 0.85),
        420.0,
        0.85,
        (1.0, 0.88, 0.71),
    )""",
"""    created["key"] = _area(
        "warm key light",
        (-1.85, -2.10, 2.30),
        (0.05, -0.05, 0.85),
        540.0,
        0.68,
        (1.0, 0.86, 0.66),
    )""")
s = s.replace("""        16.0,
        2.20,
        (1.0, 0.90, 0.78),""", """        7.0,
        2.20,
        (1.0, 0.90, 0.78),""")
s = s.replace("""        32.0,
        2.60,
        (0.86, 0.90, 1.0),""", """        16.0,
        2.60,
        (0.86, 0.90, 1.0),""")
s = s.replace('background.inputs["Strength"].default_value = 0.20',
              'background.inputs["Strength"].default_value = 0.11')
s = s.replace("scene.cycles.diffuse_bounces = 4", "scene.cycles.diffuse_bounces = 2")
s = s.replace('scene.view_settings.exposure = -0.10', 'scene.view_settings.exposure = -0.05')
open(p, 'w').write(s)
print("D1 patch applied")
