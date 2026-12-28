"""Step 9a (M1911DeadeyeGrip_20261228 — Pure Blender 5.1, ZERO PIL):
Extract standalone M1911 exclusive Special Rear Grip StaticMesh
(SM_M1911_DeadeyeGrip, 4 explicit LODs, single slot M_N9DE_Ivory -> MI_N9DE_Ivory, +0 MB VRAM!)
from approved R3 baked master M1911_DE_BakedMaster.blend (DE_Walnut_Merged: pure ivory convex grip
panels + high-relief 3D 18K golden Sheriff Star + 4 countersunk 18K gold screws).
Also renders high-res 1024x1024 Cycles transparent studio hero icon of the left (+X) panel!
"""
import json
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

SRC_PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227")
BAKED_BLEND = SRC_PROD / "Model_R3" / "M1911_DE_BakedMaster.blend"
TEX_DIR = SRC_PROD / "Textures_4K_R3"
REF_FBX = SRC_PROD / "RefExport" / "SK_N9_Manny.fbx"

OUT_PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeGrip_20261228")
FBX_DIR = OUT_PROD / "FBX_Grip"
ICON_RAW = OUT_PROD / "IconsRaw"
ICON_OUT = OUT_PROD / "IconsOut"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911DeadeyeGrip_20261228")

for d in (FBX_DIR, ICON_RAW, ICON_OUT / "FramedFirearms", REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

assert BAKED_BLEND.is_file(), f"Missing baked master: {BAKED_BLEND}"
assert REF_FBX.is_file(), f"Missing factory ref FBX: {REF_FBX}"

# 1. Measure Factory SK_N9_Manny M_N9_Walnut bounding box for alignment gate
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

# 2. Load DE_Walnut_Merged from R3 baked master (exact UVMap -> T_N9DE_Ivory_{BC,ORM,N}.png!)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
with bpy.data.libraries.load(str(BAKED_BLEND), link=False) as (src_d, dst_d):
    dst_d.objects = [n for n in ("DE_Walnut_Merged",) if n in src_d.objects]
assert len(dst_d.objects) == 1, f"Expected DE_Walnut_Merged, found {dst_d.objects}"

hero = dst_d.objects[0]
scene.collection.objects.link(hero)
hero.name = "SM_M1911_DeadeyeGrip"

# Bake world transform cleanly into mesh vertices (exact SK_N9_Manny component space!)
hero.data.transform(hero.matrix_world)
hero.matrix_world.identity()

for m in list(bpy.data.materials):
    bpy.data.materials.remove(m, do_unlink=True)
mat_slot = bpy.data.materials.new("M_N9DE_Ivory")
mat_slot.use_nodes = True

hero.data.materials.clear()
hero.data.materials.append(mat_slot)
for p in hero.data.polygons:
    p.material_index = 0
assert hero.data.uv_layers, "Missing UVMap on DE_Walnut_Merged"
hero.data.uv_layers[0].name = "UVMap"
while len(hero.data.uv_layers) > 1:
    hero.data.uv_layers.remove(hero.data.uv_layers[-1])

# Triangulate keeping custom split normals
bpy.ops.object.select_all(action="DESELECT")
hero.select_set(True)
bpy.context.view_layer.objects.active = hero
mt = hero.modifiers.new("Tri", "TRIANGULATE")
mt.keep_custom_normals = True
bpy.ops.object.modifier_apply(modifier=mt.name)

g_pts = [v.co for v in hero.data.vertices]
de_min = [round(min(v[k] for v in g_pts) * 1000.0, 2) for k in range(3)]
de_max = [round(max(v[k] for v in g_pts) * 1000.0, 2) for k in range(3)]
print(f"DEADEYE_GRIP_BBOX_MM   min={de_min} max={de_max} tris={len(hero.data.polygons)}", flush=True)

# Save editable .blend source
bpy.ops.wm.save_as_mainfile(filepath=str(FBX_DIR / "SM_M1911_DeadeyeGrip_Editable.blend"))

# 3. Export 4 Explicit LODs (LOD0..LOD3) matching SK_N9_Manny FBX axis_forward='-Y', axis_up='Z'!
lod_ratios = [(0, 1.0), (1, 0.50), (2, 0.25), (3, 0.12)]
lod_records = []
for lod_idx, ratio in lod_ratios:
    dup = hero.copy()
    dup.data = hero.data.copy()
    dup.name = f"SM_M1911_DeadeyeGrip_LOD{lod_idx}"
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
    out_fbx = FBX_DIR / f"SM_M1911_DeadeyeGrip_LOD{lod_idx}.fbx"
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
    print(f"EXPORTED_DE_GRIP_LOD{lod_idx} tris={tris} bytes={out_fbx.stat().st_size}", flush=True)
    me_d = dup.data
    bpy.data.objects.remove(dup, do_unlink=True)
    bpy.data.meshes.remove(me_d, do_unlink=True)

manifest = {
    "asset_name": "SM_M1911_DeadeyeGrip",
    "slot": "M_N9DE_Ivory",
    "material_pkg": "/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials/MI_N9DE_Ivory",
    "factory_walnut_bbox_mm": {"min": ref_min, "max": ref_max},
    "deadeye_grip_bbox_mm": {"min": de_min, "max": de_max},
    "lods": lod_records,
}
(OUT_PROD / "deadeye_grip_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

# 4. Render High-Res 1024x1024 Cycles Transparent Hero Icon (Left +X Ivory Panel + 3D Gold Sheriff Star + Gold Screws!)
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

nt = mat_slot.node_tree
nt.nodes.clear()
out_n = nt.nodes.new("ShaderNodeOutputMaterial")
bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
bsdf.inputs["Specular IOR Level"].default_value = 0.45
if "Coat Weight" in bsdf.inputs:
    bsdf.inputs["Coat Weight"].default_value = 0.12
nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])


def load_img_node(fname, cs):
    im = bpy.data.images.load(str(TEX_DIR / fname))
    im.colorspace_settings.name = cs
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = im
    return n


t_bc  = load_img_node("T_N9DE_Ivory_BC.png", "sRGB")
t_orm = load_img_node("T_N9DE_Ivory_ORM.png", "Non-Color")
t_nrm = load_img_node("T_N9DE_Ivory_N.png", "Non-Color")

sep = nt.nodes.new("ShaderNodeSeparateColor")
nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

# DirectX -Y -> OpenGL +Y normal flip for Cycles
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

scene.render.engine = "CYCLES"
scene.cycles.samples = 96
scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.render.resolution_x = 1024
scene.render.resolution_y = 1024
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Punchy"
scene.view_settings.exposure = 0.05
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("CUDA", "OPTIX"):
        prefs.compute_device_type = backend
        prefs.get_devices()
        if any(d.type == backend for d in prefs.devices):
            for d in prefs.devices:
                d.use = (d.type == backend)
            scene.cycles.device = "GPU"
            break
except Exception:
    scene.cycles.device = "CPU"

l_pts = [v.co for v in icon_obj.data.vertices]
center = Vector((
    0.5 * (min(v.x for v in l_pts) + max(v.x for v in l_pts)),
    0.5 * (min(v.y for v in l_pts) + max(v.y for v in l_pts)),
    0.5 * (min(v.z for v in l_pts) + max(v.z for v in l_pts)),
))

# Crisp 3/4 oblique angle showing pure ivory sheen, high-relief 3D 18K golden sheriff star & gold screws!
cam_data = bpy.data.cameras.new("IconCam")
cam_data.lens = 85.0
cam_obj = bpy.data.objects.new("IconCam", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj
cam_dir = Vector((0.91, -0.33, 0.25)).normalized()
cam_obj.location = center + cam_dir * 0.255
cam_obj.rotation_euler = (center - cam_obj.location).to_track_quat("-Z", "Y").to_euler()


def add_area(name, offset, energy, size, color):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = energy
    ld.size = size
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = center + Vector(offset)
    lo.rotation_euler = (center - lo.location).to_track_quat("-Z", "Y").to_euler()


# Warm champagne studio key + cool sky fill + crisp gold specular rim
add_area("Key",  (0.32, -0.26,  0.26), 5.2, 0.26, (1.00, 0.95, 0.86))
add_area("Fill", (0.30,  0.28, -0.06), 2.0, 0.34, (0.76, 0.86, 1.00))
add_area("Rim",  (0.12, -0.20,  0.34), 4.6, 0.18, (1.00, 0.88, 0.62))

w = bpy.data.worlds.new("StudioW")
w.use_nodes = True
bg = w.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.03, 0.035, 0.048, 1.0)
    bg.inputs[1].default_value = 0.28
scene.world = w

raw_icon = ICON_RAW / "ue_m1911_reargrip_m1911_deadeye_grip.png"
scene.render.filepath = str(raw_icon)
bpy.ops.render.render(write_still=True)
assert raw_icon.is_file(), f"Missing rendered raw icon {raw_icon}"
print(f"STEP9A_DEADEYE_GRIP_OK -> {raw_icon}", flush=True)
