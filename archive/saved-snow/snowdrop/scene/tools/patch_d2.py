"""One-off patch for the colour and face readability pass."""
p = 'snowlib/character.py'
s = open(p).read()

# The guard hair was a flat pale blue, which dropped stray blue specks
# across the cream. It now carries the same two tone split.
s = s.replace(
'        "fur_guard": mats.hair_material("hamster guard hair", (0.700, 0.830, 0.920)),',
'        "fur_guard": mats.hair_hamster_material(\n'
'            "hamster guard hair", (0.185, 0.520, 0.800), (0.800, 0.775, 0.735), PINK\n'
'        ),')

# A smaller, darker tongue and a deeper mouth, so the smile reads as a
# smile rather than a clown mouth.
s = s.replace(
"""        (0.042, 0.022, 0.016),
        materials["tongue"],""",
"""        (0.030, 0.017, 0.013),
        materials["tongue"],""")
s = s.replace(
"""    mouth_centre = mouth_location + Vector((0.0, -0.020, -0.006))""",
"""    mouth_centre = mouth_location + Vector((0.0, -0.020, -0.016))""")
s = s.replace(
"""        (0.095, 0.030, 0.040),
        materials["mouth"],""",
"""        (0.088, 0.028, 0.034),
        materials["mouth"],""")

# The eyes need a clear, small catchlight.
s = s.replace('"tongue": mats.plush_material("tongue", (0.880, 0.430, 0.450), roughness=0.42),',
              '"tongue": mats.plush_material("tongue", (0.720, 0.270, 0.300), roughness=0.45),')
s = s.replace('"mouth": mats.principled("mouth interior", (0.200, 0.055, 0.070), 0.45),',
              '"mouth": mats.principled("mouth interior", (0.115, 0.028, 0.036), 0.48),')
open(p, 'w').write(s)

p = 'snowlib/mats.py'
s = open(p).read()
# Softer boundaries between the cream and the blue.
s = s.replace('    front = ramp("Y", 0.20, -0.10)', '    front = ramp("Y", 0.30, -0.10)')
s = s.replace('    left = ramp("X", 0.06, -0.18)', '    left = ramp("X", 0.12, -0.22)')
s = s.replace('    belly = ramp("Z", 0.92, 0.60)', '    belly = ramp("Z", 1.00, 0.56)')
open(p, 'w').write(s)

p = 'snowlib/stage.py'
s = open(p).read()
s = s.replace("""        (-1.10, -1.55, 1.70),
        (0.10, -0.44, 1.20),
        11.0,
        0.42,""",
"""        (-1.02, -1.48, 1.66),
        (0.10, -0.44, 1.20),
        26.0,
        0.22,""")
open(p, 'w').write(s)
print("D2 patch applied")
