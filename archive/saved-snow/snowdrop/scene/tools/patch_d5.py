"""Wire the motion clips into the build and the renderer."""
p = 'snowlib/motion.py'
s = open(p).read()
s = s.replace(
"""SHOULDER = {-1: (-0.430, -0.060, 0.720), 1: (0.430, -0.060, 0.720)}""",
"""SHOULDER = {-1: (-0.430, -0.060, 0.720), 1: (0.430, -0.060, 0.720)}

# Where each clip lives on the timeline. The main frames keep 1-25, 30, 31.
CLIP_RANGES = {
    "hello": (100, 12),
    "idle": (200, 4),
    "blink": (300, 2),
    "nap": (400, 3),
}""")
s = s.replace("""    # --- hello: the ball is pushed down, bounces and rolls off ------------
    start = 100
    count = 12""",
"""    # --- hello: the ball is pushed down, bounces and rolls off ------------
    start, count = CLIP_RANGES["hello"]""")
s = s.replace("""    start = 200
    count = 4""", """    start, count = CLIP_RANGES["idle"]""")
s = s.replace("""    start = 300
    count = 2""", """    start, count = CLIP_RANGES["blink"]""")
s = s.replace("""    start = 400
    count = 3""", """    start, count = CLIP_RANGES["nap"]""")
open(p, 'w').write(s)

p = 'build_scene.py'
s = open(p).read()
s = s.replace("from snowlib import character, config, diorama, geom, stage  # noqa: E402",
              "from snowlib import character, config, diorama, geom, motion, stage  # noqa: E402")
s = s.replace("    stage.animate_states(created, ball, materials[\"rainbow_strength\"])",
              "    stage.animate_states(created, ball, materials[\"rainbow_strength\"])\n"
              "    motion.build_motion(created, ball)")
open(p, 'w').write(s)

p = 'render.py'
s = open(p).read()
s = s.replace("from snowlib import config, geom  # noqa: E402",
              "from snowlib import config, geom, motion  # noqa: E402")
s = s.replace(
"""def main() -> None:""",
"""def render_motion() -> None:
    \"\"\"Render the real keyed motion clips for the player.\"\"\"
    configure(samples=18, resolution=(960, 720), threshold=0.03)
    for name, (start, count) in motion.CLIP_RANGES.items():
        directory = os.path.join(HERE, "motion", name)
        os.makedirs(directory, exist_ok=True)
        for index in range(count):
            render_to(os.path.join(directory, f"{index:02d}.png"), start + index)


def main() -> None:""")
s = s.replace("""    elif mode == "candidates":
        render_candidates()""",
"""    elif mode == "candidates":
        render_candidates()
    elif mode == "motion":
        render_motion()""")
open(p, 'w').write(s)
print("D5 patch applied")
