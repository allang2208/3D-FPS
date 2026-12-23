"""Bake UE 5.8 4K/2K PBR+Emissive Atlases, Decimate & Export V4 Ember Railgun FBXs, and Render Medallion Cutout.

Inputs:
  - F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\Meshy_EmberRailgun_20261223\V4_UE_Master\Meshy_EmberRailgun_V4_ProductionMaster.blend
  - ...\Textures_Refined4K\T_Ember_Body_{BaseColor,NormalGL,Roughness,Metallic,Emissive}.png

Outputs (in V4_UE_Master\):
  - Textures_UE\ (12 runtime streaming PBR/Emissive textures):
      * T_FL_R25_EmberBody_{BaseColor,NormalDX,ORM,Emissive}.png   (4096x4096)
      * T_FL_R25_CNCHardware_{BaseColor,NormalDX,ORM,Emissive}.png (4096x4096, shared by Exterior & OpticClear!)
      * T_FL_R25_CoreRotor_{BaseColor,NormalDX,ORM,Emissive}.png   (2048x2048, normalized crimson Emissive!)
  - FBX\ (3 clean Non-Nanite LOD0 FBXs ready for UE 4-LOD generation):
      * SM_AKM_RedRidge_Exterior_V4.fbx   (2 slots: M_FL_R25_EmberBody, M_FL_R25_CNCHardware; ~44k tris)
      * SM_AKM_RedRidge_OpticClear_V4.fbx (2 slots: M_FL_R25_EmberBody, M_FL_R25_CNCHardware; ~42k tris)
      * SM_AKM_FireLance_Rotor_V4.fbx     (1 slot:  M_FL_R25_CoreRotor; local pivot (0,0,0) around Y; ~5.5k tris)
  - V4_EmberRailgun_Cutout_RGBA.png (high-res orthographic hero RGBA cutout for Gunsmith medallion icon!)
"""
import json
import math
from pathlib import Path
import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector

ROOT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\Meshy_EmberRailgun_20261223")
V4_DIR   = ROOT_DIR / "V4_UE_Master"
SRC_BLEND = V4_DIR / "Meshy_EmberRailgun_V4_ProductionMaster.blend"
REF_TEX  = ROOT_DIR / "Textures_Refined4K"
OUT_TEX  = V4_DIR / "Textures_UE"
OUT_FBX  = V4_DIR / "FBX"
OUT_TEX.mkdir(parents=True, exist_ok=True)
OUT_FBX.mkdir(parents=True, exist_ok=True)

CX = 0.08
ROTOR_Y = 2.35
ROTOR_Z = 4.95

def to_ue(v_bl):
    return (v_bl.x * 100.0, -v_bl.y * 100.0, v_bl.z * 100.0)

def lin_to_srgb(arr):
    x = np.clip(arr, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1.0 / 2.4) - 0.055)

def load_raw_rgb_f32(path):
    """Load PNG raw bytes as top-down [0..1] float32 RGB without color-space conversion."""
    img = bpy.data.images.load(str(path), check_existing=False)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size[0], img.size[1]
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    arr = buf.reshape(h, w, 4)[::-1, :, :3].copy()
    bpy.data.images.remove(img)
    return arr

def save_rgb_u8(arr_f, path, is_srgb=False):
    if is_srgb:
        arr_f = lin_to_srgb(arr_f)
    arr_f = np.clip(arr_f, 0.0, 1.0).astype(np.float32)
    h, w, _ = arr_f.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = arr_f[::-1, :, :]
    img = bpy.data.images.new(path.stem, width=w, height=h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    print(f"SAVED_TEX: {path.name} ({w}x{h}, sRGB={is_srgb})", flush=True)

def find_bsdf(mat):
    if not mat or not mat.use_nodes:
        return None
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    return None

def find_output(mat):
    if not mat or not mat.use_nodes:
        return None
    for n in mat.node_tree.nodes:
        if n.type == "OUTPUT_MATERIAL":
            return n
    return None

# ---------------------------------------------------------------------------
# 1. Open V4 Production Master & Fix 2mm Stator Ceiling Hairline Cleanly
# ---------------------------------------------------------------------------
bpy.ops.wm.open_mainfile(filepath=str(SRC_BLEND))
scene = bpy.context.scene
col = scene.collection

# Tighten CNC_Stator_Chamber upper cap vertices inside sloped dust-cover bevel (0.000mm protrusion!)
stator = bpy.data.objects["CNC_Stator_Chamber"]
bm_fix = bmesh.new()
bm_fix.from_mesh(stator.data)
mw_s = stator.matrix_world
mw_s_inv = mw_s.inverted()
clamped_v = 0
for v in bm_fix.verts:
    w = mw_s @ v.co
    x_ue, y_ue, z_ue = w.x * 100.0, -w.y * 100.0, w.z * 100.0
    if z_ue > 6.26:
        new_x = max(CX - 1.66, min(CX + 1.66, x_ue))
        new_z = min(6.68, z_ue)
        if abs(new_x - x_ue) > 1e-4 or abs(new_z - z_ue) > 1e-4:
            v.co = mw_s_inv @ Vector((new_x * 0.01, -y_ue * 0.01, new_z * 0.01))
            clamped_v += 1
bm_fix.to_mesh(stator.data)
bm_fix.free()
stator.data.update()
print(f"STATOR_HAIRLINE_CLAMPED: {clamped_v} verts", flush=True)
bpy.ops.wm.save_as_mainfile(filepath=str(SRC_BLEND))

# Configure Cycles GPU (prefer OPTIX -> fallback CUDA)
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.refresh_devices()
chosen_backend = None
for backend in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = backend
        prefs.get_devices()
        devs = [d for d in prefs.devices if d.type == backend]
        if devs:
            for d in prefs.devices:
                d.use = (d.type == backend)
            chosen_backend = backend
            break
    except Exception:
        continue
scene.cycles.device = "GPU"
scene.cycles.use_denoising = False
print(f"CYCLES_BAKE_DEVICE: {chosen_backend}", flush=True)

# ---------------------------------------------------------------------------
# 2. Generic Metallic-Safe Cycles Bake Helpers
# ---------------------------------------------------------------------------
def set_active_bake_image(mats, img):
    nodes_added = []
    for m in mats:
        if not m or not m.use_nodes:
            continue
        nt = m.node_tree
        for n in nt.nodes:
            n.select = False
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.name = "__BAKE_TARGET__"
        tn.image = img
        tn.select = True
        nt.nodes.active = tn
        nodes_added.append((nt, tn))
    return nodes_added

def cleanup_bake_nodes(nodes_added):
    for nt, tn in nodes_added:
        try:
            nt.nodes.remove(tn)
        except Exception:
            pass

def bake_channel_via_emit(obj, mats, res, channel_name, margin=16, samples=1):
    """Metallic-safe bake of Principled BSDF input ('Base Color', 'Roughness', 'Metallic', 'Emissive_Norm')."""
    saved_links = []
    temp_nodes = []
    for m in mats:
        if not m or not m.use_nodes:
            continue
        nt = m.node_tree
        bsdf = find_bsdf(m)
        out = find_output(m)
        if not bsdf or not out:
            continue
        # Save original Surface link
        orig_from = out.inputs["Surface"].links[0].from_socket if out.inputs["Surface"].is_linked else None
        saved_links.append((nt, out, orig_from))

        emi = nt.nodes.new("ShaderNodeEmission")
        emi.inputs["Strength"].default_value = 1.0
        temp_nodes.append((nt, emi))

        if channel_name == "Emissive_Norm":
            # Emit PURE normalized emission color (strength 1.0) ONLY on emissive materials (strength > 0.05)!
            str_inp = bsdf.inputs["Emission Strength"]
            is_emissive = str_inp.is_linked or (float(str_inp.default_value) > 0.05)
            if is_emissive:
                ec = bsdf.inputs["Emission Color"]
                if ec.is_linked:
                    nt.links.new(ec.links[0].from_socket, emi.inputs["Color"])
                else:
                    emi.inputs["Color"].default_value = tuple(ec.default_value)
            else:
                emi.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
        else:
            inp = bsdf.inputs[channel_name]
            if inp.is_linked:
                nt.links.new(inp.links[0].from_socket, emi.inputs["Color"])
            else:
                dv = inp.default_value
                if isinstance(dv, (float, int)):
                    emi.inputs["Color"].default_value = (float(dv), float(dv), float(dv), 1.0)
                else:
                    emi.inputs["Color"].default_value = tuple(dv)
        nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])

    img = bpy.data.images.new(f"Bake_{obj.name}_{channel_name}", width=res, height=res, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    bake_nodes = set_active_bake_image(mats, img)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    scene.cycles.samples = samples
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.margin = margin
    scene.render.bake.use_clear = True
    bpy.ops.object.bake(type="EMIT", margin=margin, use_clear=True)

    buf = np.empty(res * res * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    arr = buf.reshape(res, res, 4)[::-1, :, :3].copy()

    cleanup_bake_nodes(bake_nodes)
    bpy.data.images.remove(img)
    for nt, out, orig_from in saved_links:
        if orig_from is not None:
            nt.links.new(orig_from, out.inputs["Surface"])
    for nt, tn in temp_nodes:
        try:
            nt.nodes.remove(tn)
        except Exception:
            pass
    return arr

def bake_normal_dx(obj, mats, res, margin=16):
    img = bpy.data.images.new(f"Bake_{obj.name}_Normal", width=res, height=res, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    bake_nodes = set_active_bake_image(mats, img)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    scene.cycles.samples = 1
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.normal_space = "TANGENT"
    scene.render.bake.normal_r = "POS_X"
    scene.render.bake.normal_g = "POS_Y"
    scene.render.bake.normal_b = "POS_Z"
    bpy.ops.object.bake(type="NORMAL", margin=margin, use_clear=True)

    buf = np.empty(res * res * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    arr = buf.reshape(res, res, 4)[::-1, :, :3].copy()
    # Convert OpenGL (+Y) -> UE 5.8 DirectX (-Y)!
    arr[:, :, 1] = 1.0 - arr[:, :, 1]

    cleanup_bake_nodes(bake_nodes)
    bpy.data.images.remove(img)
    return arr

def bake_ao_map(obj, res, distance=0.045, samples=24, margin=16):
    m = bpy.data.materials.new(f"__AO_{obj.name}")
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emi = nt.nodes.new("ShaderNodeEmission")
    ao  = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = samples
    ao.inputs["Distance"].default_value = distance
    nt.links.new(ao.outputs["AO"], emi.inputs["Color"])
    nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
    img = bpy.data.images.new(f"Bake_{obj.name}_AO", width=res, height=res, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = img
    nt.nodes.active = tn

    orig_mats = list(obj.data.materials)
    obj.data.materials.clear()
    obj.data.materials.append(m)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    scene.cycles.samples = samples
    scene.render.bake.use_selected_to_active = False
    bpy.ops.object.bake(type="EMIT", margin=margin, use_clear=True)

    buf = np.empty(res * res * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    arr = buf.reshape(res, res, 4)[::-1, :, 0].copy()

    obj.data.materials.clear()
    for om in orig_mats:
        obj.data.materials.append(om)
    bpy.data.images.remove(img)
    bpy.data.materials.remove(m)
    return np.clip(arr, 0.0, 1.0)

# ---------------------------------------------------------------------------
# 3. Prepare Visibility (Hide Factory AKM Context & Lights for Clean Baking)
# ---------------------------------------------------------------------------
meshy = bpy.data.objects["Meshy_EmberRailgun_Chassis"]
rotor_src = bpy.data.objects["SM_AKM_FireLance_Rotor"]
CNC_SHARED_NAMES = [
    "CNC_Flared_Magwell",
    "CNC_Monolithic_TopRail",
    "CNC_Stator_Chamber",
    "CNC_Lower_PicatinnyRail",
    "CNC_Coaxial_MuzzleCollar",
]
CNC_RAISED_NAME = "CNC_IronSights_Raised"
CNC_FOLDED_NAME = "CNC_IronSights_Folded"
ALL_CNC_NAMES = CNC_SHARED_NAMES + [CNC_RAISED_NAME, CNC_FOLDED_NAME]

for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = True
        o.hide_viewport = False

# ---------------------------------------------------------------------------
# 4. Pack Texture Set 1: M_FL_R25_EmberBody (4K Refined PBR + True Contact AO!)
# ---------------------------------------------------------------------------
print("=== [1/3] Packing & Baking 4K M_FL_R25_EmberBody ===", flush=True)
# Unhide Meshy + shared CNC parts + raised irons as AO occluders so magwell/rail junctions have true dark AO!
meshy.hide_render = False
for n in CNC_SHARED_NAMES + [CNC_RAISED_NAME]:
    bpy.data.objects[n].hide_render = False

ao_body = bake_ao_map(meshy, res=4096, distance=0.045, samples=20, margin=16)

for n in CNC_SHARED_NAMES + [CNC_RAISED_NAME]:
    bpy.data.objects[n].hide_render = True
meshy.hide_render = True

bc_body  = load_raw_rgb_f32(REF_TEX / "T_Ember_Body_BaseColor.png")
nrm_gl   = load_raw_rgb_f32(REF_TEX / "T_Ember_Body_NormalGL.png")
rgh_body = load_raw_rgb_f32(REF_TEX / "T_Ember_Body_Roughness.png")[:, :, 0]
met_body = load_raw_rgb_f32(REF_TEX / "T_Ember_Body_Metallic.png")[:, :, 0]
emi_body = load_raw_rgb_f32(REF_TEX / "T_Ember_Body_Emissive.png")

# Flip Normal Green Channel OpenGL -> DirectX for UE 5.8!
nrm_dx = nrm_gl.copy()
nrm_dx[:, :, 1] = 1.0 - nrm_dx[:, :, 1]
# Pack ORM (R=Contact AO blended softly so dark inner crevices look rich, G=Roughness, B=Metallic)
ao_f = np.clip(0.18 + 0.82 * ao_body, 0.0, 1.0)
orm_body = np.stack([ao_f, rgh_body, met_body], axis=-1)

# bc_body and emi_body are already sRGB-encoded raw bytes, so is_srgb=False preserves exact bytes!
save_rgb_u8(bc_body,  OUT_TEX / "T_FL_R25_EmberBody_BaseColor.png", is_srgb=False)
save_rgb_u8(nrm_dx,   OUT_TEX / "T_FL_R25_EmberBody_NormalDX.png",  is_srgb=False)
save_rgb_u8(orm_body, OUT_TEX / "T_FL_R25_EmberBody_ORM.png",       is_srgb=False)
save_rgb_u8(emi_body, OUT_TEX / "T_FL_R25_EmberBody_Emissive.png",  is_srgb=False)
print("PACKED_EMBER_BODY_4K: 4x4096 textures OK", flush=True)

# ---------------------------------------------------------------------------
# 5. Build Shared Unified CNC Hardware Mesh + Non-Overlapping 4K Atlas Bake!
#    Tag each polygon with int attribute `cnc_role`: 0=shared, 1=raised, 2=folded
#    so Exterior (0+1) and OpticClear (0+2) share 100.0% IDENTICAL 4K atlas (+0 MB VRAM!).
# ---------------------------------------------------------------------------
print("=== [2/3] Unwrapping & Baking 4K M_FL_R25_CNCHardware (Shared Exterior+OpticClear Atlas) ===", flush=True)
cnc_copies = []
for name in ALL_CNC_NAMES:
    src_o = bpy.data.objects[name]
    cp = src_o.copy()
    cp.data = src_o.data.copy()
    cp.name = f"__CNC_Bake_{name}"
    col.objects.link(cp)
    # Apply Weighted Normal & transform cleanly
    bpy.ops.object.select_all(action="DESELECT")
    cp.select_set(True)
    bpy.context.view_layer.objects.active = cp
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for mod in list(cp.modifiers):
        try:
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception:
            cp.modifiers.remove(mod)
    # Tag role attribute per face
    role_val = 1 if name == CNC_RAISED_NAME else (2 if name == CNC_FOLDED_NAME else 0)
    if "cnc_role" not in cp.data.attributes:
        cp.data.attributes.new("cnc_role", "INT", "FACE")
    attr = cp.data.attributes["cnc_role"]
    attr.data.foreach_set("value", [role_val] * len(cp.data.polygons))
    cnc_copies.append(cp)

bpy.ops.object.select_all(action="DESELECT")
for cp in cnc_copies:
    cp.select_set(True)
bpy.context.view_layer.objects.active = cnc_copies[0]
bpy.ops.object.join()
cnc_atlas = bpy.context.active_object
cnc_atlas.name = "__CNC_Unified_Atlas"
cnc_atlas.hide_render = False

# Apply crisp 44-deg CNC edge split BEFORE baking tangent-space NormalDX so exported normals match 100.0%!
es_cnc = cnc_atlas.modifiers.new("CNCSharp", "EDGE_SPLIT")
es_cnc.split_angle = math.radians(44.0)
bpy.ops.object.modifier_apply(modifier=es_cnc.name)

# Clean Smart UV Project across ALL 7 CNC parts on ONE non-overlapping 0..1 atlas!
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(60.0), island_margin=0.004, scale_to_bounds=True)
bpy.ops.object.mode_set(mode="OBJECT")

cnc_mats = list(cnc_atlas.data.materials)
cnc_bc  = bake_channel_via_emit(cnc_atlas, cnc_mats, 4096, "Base Color", margin=16, samples=1)
cnc_rgh = bake_channel_via_emit(cnc_atlas, cnc_mats, 4096, "Roughness",  margin=16, samples=1)[:, :, 0]
cnc_met = bake_channel_via_emit(cnc_atlas, cnc_mats, 4096, "Metallic",   margin=16, samples=1)[:, :, 0]
cnc_emi = bake_channel_via_emit(cnc_atlas, cnc_mats, 4096, "Emissive_Norm", margin=16, samples=1)
cnc_nrm = bake_normal_dx(cnc_atlas, cnc_mats, 4096, margin=16)

# Bake AO with Meshy chassis visible as occluder (and split raised vs folded slightly? Only irons overlap on 2 lugs;
# bake AO on two masked copies and merge by role so raised & folded irons never cross-shadow each other!)
meshy.hide_render = False
cnc_atlas.hide_render = True

def make_role_copy(src_atlas, keep_roles, new_name):
    c = src_atlas.copy(); c.data = src_atlas.data.copy(); c.name = new_name
    col.objects.link(c)
    roles = [0] * len(c.data.polygons)
    c.data.attributes["cnc_role"].data.foreach_get("value", roles)
    bm = bmesh.new(); bm.from_mesh(c.data); bm.faces.ensure_lookup_table()
    del_f = [bm.faces[i] for i, r in enumerate(roles) if r not in keep_roles]
    bmesh.ops.delete(bm, geom=del_f, context="FACES")
    bm.to_mesh(c.data); bm.free(); c.data.update()
    return c

cnc_for_ext = make_role_copy(cnc_atlas, {0, 1}, "__CNC_Ext_Part")
cnc_for_opt = make_role_copy(cnc_atlas, {0, 2}, "__CNC_Opt_Part")
cnc_folded_only = make_role_copy(cnc_atlas, {2}, "__CNC_Folded_Only")

cnc_for_ext.hide_render = False
ao_cnc_ext = bake_ao_map(cnc_for_ext, res=4096, distance=0.040, samples=20, margin=16)
cnc_for_ext.hide_render = True

cnc_folded_only.hide_render = False
ao_cnc_fold = bake_ao_map(cnc_folded_only, res=4096, distance=0.040, samples=20, margin=16)
cnc_folded_only.hide_render = True
meshy.hide_render = True

# Composite AO: take minimum where folded islands are active (background of bake is clear 0 -> take max of non-zero)
# Actually AO background with use_clear=True is 0.0, while valid AO is in [0.15..1.0], so np.maximum merges cleanly!
ao_cnc = np.maximum(ao_cnc_ext, ao_cnc_fold)
ao_cnc = np.where(ao_cnc < 0.02, 1.0, 0.15 + 0.85 * ao_cnc)

cnc_orm = np.stack([ao_cnc, np.clip(cnc_rgh, 0.0, 1.0), np.clip(cnc_met, 0.0, 1.0)], axis=-1)
save_rgb_u8(cnc_bc,  OUT_TEX / "T_FL_R25_CNCHardware_BaseColor.png", is_srgb=True)
save_rgb_u8(cnc_nrm, OUT_TEX / "T_FL_R25_CNCHardware_NormalDX.png",  is_srgb=False)
save_rgb_u8(cnc_orm, OUT_TEX / "T_FL_R25_CNCHardware_ORM.png",       is_srgb=False)
save_rgb_u8(cnc_emi, OUT_TEX / "T_FL_R25_CNCHardware_Emissive.png",  is_srgb=True)

bpy.data.objects.remove(cnc_folded_only, do_unlink=True)
bpy.data.objects.remove(cnc_atlas, do_unlink=True)

# ---------------------------------------------------------------------------
# 6. Unwrap & Bake 2K M_FL_R25_CoreRotor at Exact Local Origin (0, 0, 0)!
# ---------------------------------------------------------------------------
print("=== [3/3] Unwrapping & Baking 2K M_FL_R25_CoreRotor at Origin (0,0,0) ===", flush=True)
rot_bake = rotor_src.copy()
rot_bake.data = rotor_src.data.copy()
rot_bake.name = "SM_AKM_FireLance_Rotor_Export"
col.objects.link(rot_bake)
rot_bake.location = Vector((0.0, 0.0, 0.0))
rot_bake.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
rot_bake.scale = Vector((1.0, 1.0, 1.0))
rot_bake.hide_render = False

bpy.ops.object.select_all(action="DESELECT")
rot_bake.select_set(True)
bpy.context.view_layer.objects.active = rot_bake
for mod in list(rot_bake.modifiers):
    try:
        bpy.ops.object.modifier_apply(modifier=mod.name)
    except Exception:
        rot_bake.modifiers.remove(mod)

# Apply crisp 46-deg edge split BEFORE baking tangent-space NormalDX so exported normals match 100.0%!
es_r = rot_bake.modifiers.new("RotorSharp", "EDGE_SPLIT")
es_r.split_angle = math.radians(46.0)
bpy.ops.object.modifier_apply(modifier=es_r.name)

bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.008, scale_to_bounds=True)
bpy.ops.object.mode_set(mode="OBJECT")

rot_mats = list(rot_bake.data.materials)
rot_bc  = bake_channel_via_emit(rot_bake, rot_mats, 2048, "Base Color",    margin=12, samples=1)
rot_rgh = bake_channel_via_emit(rot_bake, rot_mats, 2048, "Roughness",     margin=12, samples=1)[:, :, 0]
rot_met = bake_channel_via_emit(rot_bake, rot_mats, 2048, "Metallic",      margin=12, samples=1)[:, :, 0]
rot_emi = bake_channel_via_emit(rot_bake, rot_mats, 2048, "Emissive_Norm", margin=12, samples=1)
rot_nrm = bake_normal_dx(rot_bake, rot_mats, 2048, margin=12)
rot_ao  = bake_ao_map(rot_bake, res=2048, distance=0.025, samples=24, margin=12)
rot_ao  = np.clip(0.18 + 0.82 * rot_ao, 0.0, 1.0)
rot_orm = np.stack([rot_ao, np.clip(rot_rgh, 0.0, 1.0), np.clip(rot_met, 0.0, 1.0)], axis=-1)

save_rgb_u8(rot_bc,  OUT_TEX / "T_FL_R25_CoreRotor_BaseColor.png", is_srgb=True)
save_rgb_u8(rot_nrm, OUT_TEX / "T_FL_R25_CoreRotor_NormalDX.png",  is_srgb=False)
save_rgb_u8(rot_orm, OUT_TEX / "T_FL_R25_CoreRotor_ORM.png",       is_srgb=False)
save_rgb_u8(rot_emi, OUT_TEX / "T_FL_R25_CoreRotor_Emissive.png",  is_srgb=True)
rot_bake.hide_render = True

# ---------------------------------------------------------------------------
# 7. Clean Decimation (Preserving UV Seams & Hard Edges) + Export 3 UE FBXs!
# ---------------------------------------------------------------------------
print("=== Exporting 3 Clean UE 5.8 FBXs ===", flush=True)
# Create clean slot placeholder materials with exact UE target names!
M_UE_BODY = bpy.data.materials.new("M_FL_R25_EmberBody")
M_UE_CNC  = bpy.data.materials.new("M_FL_R25_CNCHardware")
M_UE_ROT  = bpy.data.materials.new("M_FL_R25_CoreRotor")

# Prepare cleanly decimated copy of Meshy_EmberRailgun_Chassis (~34k tris, UV seams preserved!)
meshy_exp = meshy.copy()
meshy_exp.data = meshy.data.copy()
meshy_exp.name = "__Meshy_Decimated_Export"
col.objects.link(meshy_exp)
bpy.ops.object.select_all(action="DESELECT")
meshy_exp.select_set(True)
bpy.context.view_layer.objects.active = meshy_exp
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# Triangulate first so Decimate ratio maps deterministically to target ~34,000 tris!
bm_tri = bmesh.new()
bm_tri.from_mesh(meshy_exp.data)
bmesh.ops.triangulate(bm_tri, faces=list(bm_tri.faces))
bm_tri.to_mesh(meshy_exp.data)
bm_tri.free()
raw_tris = len(meshy_exp.data.polygons)
target_body_tris = 34000
ratio = min(1.0, target_body_tris / max(1, raw_tris))

dec = meshy_exp.modifiers.new("CleanDecimate", "DECIMATE")
dec.decimate_type = "COLLAPSE"
dec.ratio = ratio
dec.use_collapse_triangulate = True
dec.delimit = {"UV", "SHARP"}
bpy.ops.object.modifier_apply(modifier=dec.name)

# Assign single clean material slot M_FL_R25_EmberBody to decimated body
meshy_exp.data.materials.clear()
meshy_exp.data.materials.append(M_UE_BODY)
for p in meshy_exp.data.polygons:
    p.material_index = 0
print(f"DECIMATED_BODY: {raw_tris:,} -> {len(meshy_exp.data.polygons):,} tris (ratio={ratio:.4f})", flush=True)

# Normalize CNC part UV map name to match Meshy's UV map name so Join merges into 1 clean UV channel!
body_uv_name = meshy_exp.data.uv_layers[0].name if meshy_exp.data.uv_layers else "UVMap"
for c_obj in (cnc_for_ext, cnc_for_opt):
    if c_obj.data.uv_layers:
        c_obj.data.uv_layers[0].name = body_uv_name
    c_obj.data.materials.clear()
    c_obj.data.materials.append(M_UE_CNC)
    for p in c_obj.data.polygons:
        p.material_index = 0

def join_and_export(body_src, cnc_src, out_name, fbx_path):
    b_cp = body_src.copy(); b_cp.data = body_src.data.copy(); col.objects.link(b_cp)
    c_cp = cnc_src.copy();  c_cp.data = cnc_src.data.copy();  col.objects.link(c_cp)
    bpy.ops.object.select_all(action="DESELECT")
    b_cp.select_set(True); c_cp.select_set(True)
    bpy.context.view_layer.objects.active = b_cp
    bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = out_name
    # Triangulate cleanly for deterministic UE tri count
    bm = bmesh.new(); bm.from_mesh(joined.data)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bm.to_mesh(joined.data); bm.free(); joined.data.update()

    bpy.ops.object.select_all(action="DESELECT")
    joined.select_set(True)
    bpy.context.view_layer.objects.active = joined
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, global_scale=1.0,
        apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y", axis_up="Z", use_mesh_modifiers=True,
        mesh_smooth_type="FACE", use_tspace=True, bake_anim=False,
    )
    pts = [to_ue(joined.matrix_world @ v.co) for v in joined.data.vertices]
    slots = [m.name for m in joined.data.materials]
    info = {
        "fbx": str(fbx_path),
        "tris": len(joined.data.polygons),
        "uv_channels": len(joined.data.uv_layers),
        "slots": slots,
        "min_ue": [round(min(p[i] for p in pts), 3) for i in range(3)],
        "max_ue": [round(max(p[i] for p in pts), 3) for i in range(3)],
    }
    bpy.data.objects.remove(joined, do_unlink=True)
    return info

ext_rep = join_and_export(meshy_exp, cnc_for_ext, "SM_AKM_RedRidge_Exterior",   OUT_FBX / "SM_AKM_RedRidge_Exterior_V4.fbx")
opt_rep = join_and_export(meshy_exp, cnc_for_opt, "SM_AKM_RedRidge_OpticClear", OUT_FBX / "SM_AKM_RedRidge_OpticClear_V4.fbx")

# Export SM_AKM_FireLance_Rotor_V4.fbx (centered at exact local origin (0,0,0), 1 material slot M_FL_R25_CoreRotor!)
rot_bake.data.materials.clear()
rot_bake.data.materials.append(M_UE_ROT)
for p in rot_bake.data.polygons:
    p.material_index = 0
bpy.ops.object.select_all(action="DESELECT")
rot_bake.select_set(True)
bpy.context.view_layer.objects.active = rot_bake
bm_rt = bmesh.new(); bm_rt.from_mesh(rot_bake.data)
bmesh.ops.triangulate(bm_rt, faces=list(bm_rt.faces))
bm_rt.to_mesh(rot_bake.data); bm_rt.free(); rot_bake.data.update()

rot_fbx = OUT_FBX / "SM_AKM_FireLance_Rotor_V4.fbx"
bpy.ops.export_scene.fbx(
    filepath=str(rot_fbx), use_selection=True, global_scale=1.0,
    apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
    axis_forward="-Y", axis_up="Z", use_mesh_modifiers=True,
    mesh_smooth_type="FACE", use_tspace=True, bake_anim=False,
)
r_pts = [to_ue(rot_bake.matrix_world @ v.co) for v in rot_bake.data.vertices]
rot_rep = {
    "fbx": str(rot_fbx),
    "tris": len(rot_bake.data.polygons),
    "uv_channels": len(rot_bake.data.uv_layers),
    "slots": [m.name for m in rot_bake.data.materials],
    "min_ue": [round(min(p[i] for p in r_pts), 3) for i in range(3)],
    "max_ue": [round(max(p[i] for p in r_pts), 3) for i in range(3)],
}

# Clean up temp export objects
for o in (meshy_exp, cnc_for_ext, cnc_for_opt, rot_bake):
    bpy.data.objects.remove(o, do_unlink=True)

# ---------------------------------------------------------------------------
# 8. Render Transparent Orthographic Hero Cutout of V4 Ember Railgun (+ Glowing Rotor!)
#    for the Gunsmith Medallion Icons (512x512 & 1254x1254 FramedFirearms)!
# ---------------------------------------------------------------------------
print("=== Rendering V4 Ember Railgun Transparent RGBA Medallion Cutout ===", flush=True)
for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = True
for name in ["Meshy_EmberRailgun_Chassis", "SM_AKM_FireLance_Rotor", CNC_RAISED_NAME] + CNC_SHARED_NAMES:
    bpy.data.objects[name].hide_render = False

# Brighten rotor crimson emission slightly for crisp icon readability
m_crim = bpy.data.materials.get("M_Ember_CrimsonPlasma")
if m_crim:
    bsdf_c = find_bsdf(m_crim)
    if bsdf_c:
        bsdf_c.inputs["Emission Strength"].default_value = 18.0

scene.cycles.samples = 64
scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    pass
scene.view_settings.exposure = -0.10

for o in list(bpy.data.objects):
    if o.type == "LIGHT":
        bpy.data.objects.remove(o, do_unlink=True)

def add_area(name, loc, tgt, energy, size, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.energy = energy; ld.size = size; ld.color = color
    lo = bpy.data.objects.new(name, ld)
    col.objects.link(lo)
    lo.location = Vector(loc)
    lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()

add_area("Key",  ( 1.05, -0.35,  0.75), (0.0, -0.255, 0.045), 82.0, 0.85, (1.00, 0.96, 0.92))
add_area("Fill", ( 1.15,  0.15, -0.35), (0.0, -0.255, 0.045), 38.0, 1.00, (0.86, 0.92, 1.00))
add_area("Rim",  ( 0.25, -1.00,  0.55), (0.0, -0.255, 0.045), 68.0, 0.70, (1.00, 0.91, 0.82))

pt_d = bpy.data.lights.new("RotorBounce", "POINT")
pt_d.color = (1.0, 0.04, 0.01); pt_d.energy = 1.10; pt_d.shadow_soft_size = 0.018
pt_o = bpy.data.objects.new("RotorBounce", pt_d)
col.objects.link(pt_o)
pt_o.location = Vector((CX * 0.01, -ROTOR_Y * 0.01, ROTOR_Z * 0.01))

cam_d = bpy.data.cameras.new("CamMedallion")
cam_d.type = "ORTHO"
cam_d.ortho_scale = 0.78
cam = bpy.data.objects.new("CamMedallion", cam_d)
col.objects.link(cam)
scene.camera = cam
# V4 spans Y_ue = -8.28 .. +59.40 cm -> center Y_ue = +25.56 cm -> Y_bl = -0.2556 m
cam.location = Vector((1.20, -0.256, 0.046))
cam.rotation_euler = (Vector((0.0, -0.256, 0.046)) - cam.location).to_track_quat("-Z", "Y").to_euler()

scene.render.resolution_x = 1600
scene.render.resolution_y = 600
cutout_path = V4_DIR / "V4_EmberRailgun_Cutout_RGBA.png"
scene.render.filepath = str(cutout_path)
bpy.ops.render.render(write_still=True)

report = {
    "ok": True,
    "textures_dir": str(OUT_TEX),
    "fbx_dir": str(OUT_FBX),
    "exterior": ext_rep,
    "optic_clear": opt_rep,
    "rotor": rot_rep,
    "medallion_cutout": str(cutout_path),
}
(V4_DIR / "v4_bake_export_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("V4_BAKE_EXPORT_OK:", json.dumps({"ext": ext_rep["tris"], "opt": opt_rep["tris"], "rot": rot_rep["tris"]}), flush=True)
