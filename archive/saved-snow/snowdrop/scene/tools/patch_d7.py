p = 'snowlib/stage.py'
s = open(p).read()
old = s[s.index("    # The mouth opens into a wide smile for the wish."):s.index("    for frame, strength in ((1, 0.0), (sleep - 1, 0.0), (sleep, 0.0), (wish, 0.35), (sleep + 2, 0.0)):")]
new = """    # The mouth opens for the wish through the shape key on the mouth
    # shell, so the upper lip never moves.
    motion.apply_mouth(1, created, 0.0)
    motion.apply_mouth(sleep - 1, created, 0.0)
    motion.apply_mouth(sleep, created, 0.22)
    motion.apply_mouth(wish, created, 1.0)
    motion.apply_mouth(sleep + 2, created, 0.0)

"""
s = s.replace(old, new)
open(p, 'w').write(s)
print("D7 patch applied")
