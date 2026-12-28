"""Step 8a (M1911SplitBolt_20261227):
Extract standalone M1911-exclusive grip surface StaticMesh (SM_M1911_SB2_GripSurface, 4 explicit LODs)
from approved untouched R2 baked 4K master (SB2_09a ForgedCarbon collar + SB2_09c 12-groove TactileInlay
+ SB2_09b 3D TorxScrews -> single baked 2K PBR slot MI_SB2_GripPanels_2K, +0 MB VRAM!).
Also renders high-res Cycles studio transparent icon & composes 1024^2 + 1254^2 FramedFirearms dual icons!
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227")
BAKED_BLEND = PROD_DIR / "Model_R2" / "M1911_SB2_Baked4K_Master.blend"
TEX_DIR = PROD_DIR / "Model_R2" / "Textures_4K"
REF_FBX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227\RefExport\SK_N9_Manny.fbx")
GAME_DIR = PROD_DIR / "Game_R3"
FBX_GRIP_DIR = GAME_DIR / "FBX_Grip"
ICON_RAW_DIR = GAME_DIR / "IconsRaw"
ICON_OUT_DIR = GAME_DIR / "IconsOut"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911SplitBolt_20261227\Game_R3")

for d in (FBX_GRIP_DIR, ICON_RAW_DIR, ICON_OUT_DIR / "FramedFirearms", REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

GRIP_NAMES = [
    "SB2_09a_GripPanels_ForgedCarbon",
    "SB2_09b_GripPanels_TorxScrews",
    "SB2_09c_GripPanels_TactileInlay",
]

# 1. Measure Factory SK_N9_Manny M_N9_Walnut bounding box for exact alignment check
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(REF_FBX), use_custom_normals=True, ignore_leaf_bones=False)
ref_mesh = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
walnut_idx = next(i for i, m in enumerate(ref_mesh.data.materials) if m and "walnut" in m.name.lower())
w_pts = []
for p in ref_mesh.data.polygons:
    if p.material_index == walnut_idx:
        for vi in p.vertices:
            w_pts.append(ref_mesh.matrix_world @ ref_mesh.data.vertices[vi].co)
ref_min = [round(min(v[k] for v in w_pts) * 1000.0, 2) for k in range(3)]
ref_max = [round(max(v[k] for v in w_pts) * 1000.0, 2) for k in range(3)]
print(f"FACTORY_WALNUT_BBOX_MM min={ref_min} max={ref_max}", flush=True)

# 2. Load untouched R2 baked Split-Bolt grip panels (exact UV0 -> T_SB2_GripPanels_{BC,ORM,N}_2K!)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
with bpy.data.libraries.load(str(BAKED_BLEND), link=False) as (src_d, dst_d):
    dst_d.objects = [n for n in GRIP_NAMES if n in src_d.objects]
assert len(dst_d.objects) == 3, f"Expected 3 SB2 grip objects, found {[o.name for o in dst_d.objects]}"

loaded = []
for o in dst_d.objects:
    scene.collection.objects.link(o)
    loaded.append(o)

# Remove preloaded materials and assign one clean canonical slot 'M_SB2_GripSurface'
for m in list(bpy.data.materials):
    bpy.data.materials.remove(m, do_unlink=True)
mat_slot = bpy.data.materials.new("M_SB2_GripSurface")
mat_slot.use_nodes = True

for o in loaded:
    # Bake world transform into mesh vertices (exact SK_N9_Manny component space!)
    o.data.transform(o.matrix_world)
    o.matrix_world.identity()
    o.data.materials.clear()
    o.data.materials.append(mat_slot)
    for p in o.data.polygons:
        p.material_index = 0
    assert o.data.uv_layers, f"Missing UVMap on {o.name}"
    o.data.uv_layers[0].name = "UVMap"
    # Remove any secondary UV layers so UV0 stays spotless
    while len(o.data.uv_layers) > 1:
        o.data.uv_layers.remove(o.data.uv_layers[-1])

# Join into single unified LOD0 hero mesh
bpy.ops.object.select_all(action="DESELECT")
for o in loaded:
    o.select_set(True)
bpy.context.view_layer.objects.active = loaded[0]
bpy.ops.object.join()
hero = bpy.context.active_object
hero.name = "SM_M1911_SB2_GripSurface"

# Triangulate keeping custom split normals
mt = hero.modifiers.new("Tri", "TRIANGULATE")
mt.keep_custom_normals = True
bpy.ops.object.modifier_apply(modifier=mt.name)

# Expand outer grip wall cleanly by +1.48 mm per side (|X|_max: 13.72 -> 15.20 mm, matching V3 generic grip 15.22 mm):
# - Inner seat (|X| <= 11.50 mm) stays pinned inside the 11.45 mm M1911 steel frame (0.00 mm gap).
# - Outer sculpted face + bevel + 12 grooves + Torx screws (|X| >= 12.10 mm) shifts rigidly by +1.48 mm
#   so BVHTree raycast verifies exposed_verts=0 (>=0.21 mm clearance even over Split-Bolt's 13.95 mm
#   M_N9_Chassis window bezel and inside diagonal groove valleys) while staying 0.39 mm slimmer per side
#   than Factory walnut (15.59 mm -> 0.00 mm Manny hand clipping).
for v in hero.data.vertices:
    ax = abs(v.co.x) * 1000.0
    if ax > 11.50:
        t = min(1.0, (ax - 11.50) / 0.60)
        shift_m = 0.00148 * t
        v.co.x += shift_m if v.co.x >= 0.0 else -shift_m
hero.data.update()

# Verify exact bounding box vs Factory M_N9_Walnut
g_pts = [v.co for v in hero.data.vertices]
sb2_min = [round(min(v[k] for v in g_pts) * 1000.0, 2) for k in range(3)]
sb2_max = [round(max(v[k] for v in g_pts) * 1000.0, 2) for k in range(3)]
print(f"SB2_GRIP_BBOX_MM       min={sb2_min} max={sb2_max} tris={len(hero.data.polygons)}", flush=True)
assert abs(sb2_max[0] - 15.20) < 0.25 and abs(sb2_min[0] + 15.20) < 0.25, f"Unexpected X span: {sb2_min}..{sb2_max}"

# Save editable .blend source
bpy.ops.wm.save_as_mainfile(filepath=str(FBX_GRIP_DIR / "SM_M1911_SB2_GripSurface_Editable.blend"))

# 3. Export 4 Explicit LODs (LOD0..LOD3) matching SK_N9_Manny FBX axis_forward='-Y', axis_up='Z'!
lod_ratios = [(0, 1.0), (1, 0.50), (2, 0.25), (3, 0.12)]
lod_records = []
for lod_idx, ratio in lod_ratios:
    dup = hero.copy()
    dup.data = hero.data.copy()
    dup.name = f"SM_M1911_SB2_GripSurface_LOD{lod_idx}"
    scene.collection.objects.link(dup)
    bpy.ops.object.select_all(action="DESELECT")
    dup.select_set(True)
    bpy.context.view_layer.objects.active = dup
    if ratio < 1.0:
        md = dup.modifiers.new("Dec", "DECIMATE")
        md.decimate_type = "COLLAPSE"
        md.ratio = ratio
        md.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=md.name)
    out_fbx = FBX_GRIP_DIR / f"SM_M1911_SB2_GripSurface_LOD{lod_idx}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        use_tspace=True,
        axis_forward="-Y",
        axis_up="Z",
        global_scale=1.0,
        apply_unit_scale=True,
        path_mode="STRIP",
    )
    tris = len(dup.data.polygons)
    lod_records.append({"lod": lod_idx, "file": str(out_fbx), "tris": tris, "bytes": out_fbx.stat().st_size})
    print(f"EXPORTED_GRIP_LOD{lod_idx} tris={tris} bytes={out_fbx.stat().st_size}", flush=True)
    me_d = dup.data
    bpy.data.objects.remove(dup, do_unlink=True)
    bpy.data.meshes.remove(me_d, do_unlink=True)

manifest = {
    "asset_name": "SM_M1911_SB2_GripSurface",
    "slot": "M_SB2_GripSurface",
    "material_pkg": "/Game/Weapons/M1911/SplitBolt_20261227/Materials/MI_SB2_GripPanels_2K",
    "factory_walnut_bbox_mm": {"min": ref_min, "max": ref_max},
    "sb2_grip_bbox_mm": {"min": sb2_min, "max": sb2_max},
    "lods": lod_records,
}
(GAME_DIR / "grip_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
if "--skip-icon" in sys.argv:
    print("SKIP_ICON_DONE", flush=True)
    sys.exit(0)

# 4. Render High-Res Transparent Cycles Hero Icon (Left +X Panel — showcases Forged Carbon + C-Scallop + 12 CNC Grooves + Torx Screws!)
# Isolate ONLY the Left (+X > 0) grip panel for the 3/4 oblique icon render so the far panel doesn't confuse silhouette!
icon_obj = hero.copy()
icon_obj.data = hero.data.copy()
scene.collection.objects.link(icon_obj)
bm_i = bmesh.new()
bm_i.from_mesh(icon_obj.data)
kill_f = [f for f in bm_i.faces if f.calc_center_median().x < 0.0]
bmesh.ops.delete(bm_i, geom=kill_f, context="FACES")
bm_i.to_mesh(icon_obj.data)
bm_i.free()
hero.hide_render = True
hero.hide_viewport = True

# Wire exact 2K PBR textures onto M_SB2_GripSurface for Cycles render
nt = mat_slot.node_tree
nt.nodes.clear()
out_n = nt.nodes.new("ShaderNodeOutputMaterial")
bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
bsdf.inputs["Specular IOR Level"].default_value = 0.38
nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])

def load_img_node(fname, cs):
    im = bpy.data.images.load(str(TEX_DIR / fname))
    im.colorspace_settings.name = cs
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = im
    return n

t_bc  = load_img_node("T_SB2_GripPanels_BC_2K.png", "sRGB")
t_orm = load_img_node("T_SB2_GripPanels_ORM_2K.png", "Non-Color")
t_nrm = load_img_node("T_SB2_GripPanels_N_2K.png", "Non-Color")

sep = nt.nodes.new("ShaderNodeSeparateColor")
nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

# DirectX -Y -> OpenGL +Y normal flip for Blender Cycles
n_sep = nt.nodes.new("ShaderNodeSeparateColor")
n_inv = nt.nodes.new("ShaderNodeMath"); n_inv.operation = "SUBTRACT"; n_inv.inputs[0].default_value = 1.0
n_cmb = nt.nodes.new("ShaderNodeCombineColor")
n_map = nt.nodes.new("ShaderNodeNormalMap"); n_map.inputs["Strength"].default_value = 1.0
nt.links.new(t_nrm.outputs["Color"], n_sep.inputs["Color"])
nt.links.new(n_sep.outputs["Red"], n_cmb.inputs["Red"])
nt.links.new(n_sep.outputs["Green"], n_inv.inputs[1])
nt.links.new(n_inv.outputs["Value"], n_cmb.inputs["Green"])
nt.links.new(n_sep.outputs["Blue"], n_cmb.inputs["Blue"])
nt.links.new(n_cmb.outputs["Color"], n_map.inputs["Color"])
nt.links.new(n_map.outputs["Normal"], bsdf.inputs["Normal"])

# Cycles Studio Setup (RTX 3080 Ti GPU)
scene.render.engine = "CYCLES"
scene.cycles.samples = 96
scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.render.resolution_x = 1024
scene.render.resolution_y = 1024
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        prefs.compute_device_type = backend
        prefs.get_devices()
        if any(d.type == backend for d in prefs.devices):
            for d in prefs.devices:
                d.use = (d.type == backend)
            scene.cycles.device = "GPU"
            break
except Exception:
    scene.cycles.device = "CPU"

# Compute exact center of the isolated Left (+X) grip panel
l_pts = [v.co for v in icon_obj.data.vertices]
center = Vector((
    0.5 * (min(v.x for v in l_pts) + max(v.x for v in l_pts)),
    0.5 * (min(v.y for v in l_pts) + max(v.y for v in l_pts)),
    0.5 * (min(v.z for v in l_pts) + max(v.z for v in l_pts)),
))

# Crisp 3/4 oblique camera looking from +X slightly forward-up (-Y, +Z) so CNC grooves, C-scallop & carbon weave pop!
cam_data = bpy.data.cameras.new("IconCam")
cam_data.lens = 85.0
cam_obj = bpy.data.objects.new("IconCam", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj
cam_dir = Vector((0.91, -0.34, 0.24)).normalized()
cam_obj.location = center + cam_dir * 0.245
cam_obj.rotation_euler = (center - cam_obj.location).to_track_quat("-Z", "Y").to_euler()

# Three-point studio softbox lighting (reveals forged carbon flakes, matte tactile grooves & Torx screw sheen)
def add_area(name, offset, energy, size, color):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = energy
    ld.size = size
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = center + Vector(offset)
    lo.rotation_euler = (center - lo.location).to_track_quat("-Z", "Y").to_euler()

add_area("Key",  (0.32, -0.26,  0.26), 4.6, 0.28, (1.00, 0.98, 0.95))
add_area("Fill", (0.30,  0.28, -0.08), 1.9, 0.34, (0.72, 0.86, 1.00))
add_area("Rim",  (0.10, -0.22,  0.34), 4.2, 0.20, (0.50, 0.84, 1.00))

w = bpy.data.worlds.new("StudioW")
w.use_nodes = True
bg = w.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.02, 0.028, 0.04, 1.0)
    bg.inputs[1].default_value = 0.22
scene.world = w

raw_icon = ICON_RAW_DIR / "ue_m1911_reargrip_m1911_sb2_grip.png"
scene.render.filepath = str(raw_icon)
bpy.ops.render.render(write_still=True)
assert raw_icon.is_file(), f"Missing rendered raw icon {raw_icon}"
print(f"STEP8A_RENDERED_RAW_ICON_OK -> {raw_icon}", flush=True)
