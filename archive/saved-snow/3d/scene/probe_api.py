"""Read-only API probe. Confirms the Blender 4.5 features the snow scene relies on
before the real build script is written, so failures surface as one cheap run
instead of a long render cycle."""

import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
print("PROBE_VERSION", bpy.app.version_string, flush=True)

# --- hair curve API -------------------------------------------------------
curves = bpy.data.hair_curves.new("probe_curves")
print("PROBE_HAIRCURVES_DIR", [n for n in dir(curves) if not n.startswith("_")], flush=True)
curves.add_curves([4, 4])
print("PROBE_HAIRCURVES_POINTS", len(curves.points), flush=True)
print("PROBE_HAIRCURVES_ATTRS", [a.name for a in curves.attributes], flush=True)
try:
    radius = curves.attributes.new("radius", "FLOAT", "POINT")
    print("PROBE_RADIUS_ATTR_OK", len(radius.data), flush=True)
except Exception as error:  # noqa: BLE001
    print("PROBE_RADIUS_ATTR_FAIL", repr(error), flush=True)
print("PROBE_HAIRCURVES_SETTINGS", getattr(curves, "settings", None), flush=True)
if getattr(curves, "settings", None) is not None:
    print("PROBE_HAIRCURVES_SETTINGS_DIR", [n for n in dir(curves.settings) if not n.startswith("_")], flush=True)
obj = bpy.data.objects.new("probe_hair", curves)
scene.collection.objects.link(obj)
print("PROBE_HAIR_OBJ_OK", obj.type, flush=True)

# --- principled hair shader ----------------------------------------------
mat = bpy.data.materials.new("probe_hair_mat")
mat.use_nodes = True
tree = mat.node_tree
hair = tree.nodes.new("ShaderNodeBsdfHairPrincipled")
print("PROBE_HAIR_PARAM_ENUM", [i.identifier for i in hair.bl_rna.properties["parametrization"].enum_items], flush=True)
print("PROBE_HAIR_INPUTS", [i.name for i in hair.inputs], flush=True)
print("PROBE_HAIR_OUTPUTS", [o.name for o in hair.outputs], flush=True)

# --- material node input names we rely on ---------------------------------
plain = bpy.data.materials.new("probe_plain")
plain.use_nodes = True
principled = plain.node_tree.nodes["Principled BSDF"]
print("PROBE_PRINCIPLED_INPUTS", [i.name for i in principled.inputs], flush=True)

# --- geometry ops ---------------------------------------------------------
for op, kwargs in [
    ("primitive_torus_add", dict(major_radius=1.0, minor_radius=0.1)),
    ("primitive_cone_add", dict(radius1=1.0, radius2=0.2, depth=1.0)),
    ("primitive_cylinder_add", dict(radius=1.0, depth=1.0)),
    ("primitive_ico_sphere_add", dict(subdivisions=2, radius=1.0)),
]:
    try:
        getattr(bpy.ops.mesh, op)(**kwargs)
        print("PROBE_OP_OK", op, flush=True)
    except Exception as error:  # noqa: BLE001
        print("PROBE_OP_FAIL", op, repr(error), flush=True)

# --- boolean + solidify modifiers -----------------------------------------
bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=1.0)
sphere = bpy.context.object
bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.5, location=(0, 0, 1.4))
cutter = bpy.context.object
boolean = sphere.modifiers.new("bool", "BOOLEAN")
boolean.operation = "DIFFERENCE"
boolean.object = cutter
boolean.solver = "EXACT"
try:
    bpy.context.view_layer.objects.active = sphere
    bpy.ops.object.modifier_apply(modifier="bool")
    print("PROBE_BOOL_OK", len(sphere.data.polygons), flush=True)
except Exception as error:  # noqa: BLE001
    print("PROBE_BOOL_FAIL", repr(error), flush=True)

solid = cutter.modifiers.new("solid", "SOLIDIFY")
print("PROBE_SOLIDIFY_OK", solid.thickness, hasattr(solid, "material_offset"), flush=True)

# --- cycles / view settings ----------------------------------------------
scene.render.engine = "CYCLES"
print("PROBE_CYCLES", hasattr(scene.cycles, "use_denoising"), hasattr(scene.cycles, "denoiser"),
      hasattr(scene.cycles, "adaptive_threshold"), hasattr(scene.cycles, "use_adaptive_sampling"), flush=True)
print("PROBE_DENOISERS", [i.identifier for i in scene.cycles.bl_rna.properties["denoiser"].enum_items], flush=True)
scene.view_settings.view_transform = "AgX"
print("PROBE_LOOKS", [i.identifier for i in scene.view_settings.bl_rna.properties["look"].enum_items], flush=True)
print("PROBE_FSTOP_RANGE", scene.cycles.bl_rna is not None, flush=True)

cam_data = bpy.data.cameras.new("c")
cam_data.dof.use_dof = True
cam_data.dof.aperture_fstop = 2.0
print("PROBE_FSTOP_OK", cam_data.dof.aperture_fstop, flush=True)

# --- hide_render keyframing + node socket keyframing ----------------------
bpy.ops.mesh.primitive_uv_sphere_add()
keyed = bpy.context.object
keyed.hide_render = True
keyed.keyframe_insert("hide_render", frame=1)
keyed.hide_render = False
keyed.keyframe_insert("hide_render", frame=10)
print("PROBE_HIDE_RENDER_KEYFRAME_OK", flush=True)

emissive = bpy.data.materials.new("probe_emit")
emissive.use_nodes = True
em = emissive.node_tree.nodes.new("ShaderNodeEmission")
em.inputs["Strength"].default_value = 1.0
em.inputs["Strength"].keyframe_insert("default_value", frame=1)
em.inputs["Strength"].default_value = 5.0
em.inputs["Strength"].keyframe_insert("default_value", frame=10)
print("PROBE_SOCKET_KEYFRAME_OK", flush=True)

# --- node types used by the material graph --------------------------------
for node_type in ["ShaderNodeTexNoise", "ShaderNodeTexWave", "ShaderNodeTexVoronoi",
                  "ShaderNodeValToRGB", "ShaderNodeSeparateXYZ", "ShaderNodeVectorMath",
                  "ShaderNodeMapRange", "ShaderNodeMixRGB", "ShaderNodeMix",
                  "ShaderNodeBump", "ShaderNodeTexCoord", "ShaderNodeMapping",
                  "ShaderNodeEmission", "ShaderNodeOutputWorld", "ShaderNodeBackground",
                  "ShaderNodeTexGradient", "ShaderNodeAttribute", "ShaderNodeObjectInfo"]:
    try:
        n = emissive.node_tree.nodes.new(node_type)
        print("PROBE_NODE_OK", node_type, flush=True)
    except Exception as error:  # noqa: BLE001
        print("PROBE_NODE_FAIL", node_type, repr(error), flush=True)

print("PROBE_DONE", flush=True)
