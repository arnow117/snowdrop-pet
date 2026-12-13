---
name: reference-blender-45-hair-curves
description: "Blender 4.5 fur technique (bpy.data.hair_curves) plus numpy BLAS false-warning gotcha, for the hamster diorama and future Blender work"
metadata:
  node_type: memory
  type: reference
  originSessionId: 2e98f567-41b3-43ff-9a82-8b0aa5fd1de8
  modified: 2026-12-12T02:45:06.155Z
---

Building convincing fur in Blender 4.5 (no particle system, no texture cards): write control points straight into a `bpy.data.hair_curves` datablock.

```python
curves = bpy.data.hair_curves.new(name)
curves.add_curves([POINTS_PER_STRAND] * n)      # list of per-curve point counts
curves.attributes["position"].data.foreach_set("vector", flat_xyz)
curves.attributes.new("radius", "FLOAT", "POINT").data.foreach_set("value", radii)
```

**Why:** self-contained in the .blend (no particle cache to ship), deterministic from a seed, and Cycles renders it as real curve geometry. `bpy.types.Curves` has no `.settings` attribute — the `radius` attribute is the only thickness control.

Two traps that cost real time:

1. **numpy 1.26 on this machine reports false FPU flags for ordinary matmuls.** A plain finite `(1986,3) @ (3,3)` emits "divide by zero / overflow / invalid value encountered in matmul" with a perfectly finite result — it is BLAS status-flag noise, not a real NaN. Verify with `np.isfinite(...)` and wrap in `np.errstate(divide="ignore", over="ignore", invalid="ignore")` rather than chasing a phantom bug.
2. **Broadcast an extra axis and `(N,1,3) * (N,5)` silently becomes `(N,N,3)`** — a 33k-strand fur blows up to ~26 TB. Assert every array shape before the multiply.

Also: `Object.matrix_world` is only refreshed by a depsgraph evaluation, so reading it right after setting `location` gives a stale value. Build transforms with `Matrix.LocRotScale(obj.location, obj.rotation_euler, obj.scale)` instead of forcing a `view_layer.update()` per object.

**How to apply:** when asked for realistic fur/hair in Blender, use the hair-curves path and these three guards. See [[project-saved-snow-3d-scene]] and the workspace `archive/saved-snow/3d/scene/snowlib/fur.py` implementation.
