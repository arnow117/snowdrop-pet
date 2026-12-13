p = 'snowlib/character.py'
s = open(p).read()
s = s.replace(
"""    verts: list[tuple[float, float, float]] = []
    faces: list[tuple[int, ...]] = []
    tongue_faces: list[int] = []""",
"""    middle = columns[len(columns) // 2]
    mouth_centre_point = Vector(
        (middle[0], (middle[3] + middle[4]) / 2.0, (middle[1] + middle[2]) / 2.0)
    )

    verts: list[tuple[float, float, float]] = []
    faces: list[tuple[int, ...]] = []
    tongue_faces: list[int] = []""")
s = s.replace("        (tuple(mouth_location), 0.090),", "        (tuple(mouth_centre_point), 0.090),")
open(p, 'w').write(s)
print("D6 patch applied")
