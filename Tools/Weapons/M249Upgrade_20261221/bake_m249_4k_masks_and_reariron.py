"""Pass A — Fast RTX 3080 Ti OPTIX GPU Baker for Upgraded M249 (M249_Master_R1.blend):
1. Main M249 UV0 (4096x4096) Geometry Masks (excluding arms, belts, NewBox, and RearIron so UV0 has 0 overlap!):
   - bake_m249_ao_4k.png         : Cycles 3D Ambient Occlusion (Distance=0.032m, samples=16)
   - bake_m249_edge_4k.png       : Cycles Bevel Curvature Edge Mask (Radius=0.0014m)
   - bake_m249_region_id_4k.png  : Exact RGB slot-category mask:
       R = Steel (Receiver/Cover/Riser/Charge/DustCover/Trigger) -> 255, Barrel/Muzzle/Bipod/Carry -> 160
       G = Matte Polymer (Handguard/Foregrip/RearGrip/Stock) -> 255
       B = 200-rd USGI SAW Ammo Box (OldBox) -> 255
   - bake_m249_world_y_4k.png    : Normalized longitudinal barrel Y-position (for subtle muzzle carbon soot & heat tint!)
2. Dedicated M249_Factory_RearIron 2K PBR Atlas (2048x2048):
   - T_M249_26_RearIron_BaseColor_2K.png (sRGB)
   - T_M249_26_RearIron_NormalDX_2K.png  (DirectX -Y normal)
   - T_M249_26_RearIron_ORM_2K.png       (R=AO, G=Roughness, B=Metallic)
"""
import os, time
from pathlib import Path
import numpy as np
import bpy, bmesh

BLEND_IN = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M249Upgrade_20261221\M249_Master_R1.blend")
BAKE_WORK = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\BakeMasks")
BAKE_WORK.mkdir(parents=True, exist_ok=True)
TEX_OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M249Upgrade_20261221\Textures")
TEX_OUT.mkdir(parents=True, exist_ok=True)

t0 = time.time()
bpy.ops.wm.open_mainfile(filepath=str(BLEND_IN))

# Setup Cycles OPTIX GPU fast baking
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.use_denoising = False
sc.cycles.max_bounces = 1
sc.cycles.diffuse_bounces = 0
sc.cycles.glossy_bounces = 0
sc.cycles.transmission_bounces = 0
sc.cycles.volume_bounces = 0
sc.cycles.transparent_max_bounces = 2
sc.view_settings.view_transform = "Raw"
sc.view_settings.look = "None"
sc.view_settings.exposure = 0.0
sc.render.bake.use_pass_direct = False
sc.render.bake.use_pass_indirect = False
sc.render.bake.use_pass_color = True
sc.render.bake.use_selected_to_active = False
sc.render.bake.use_clear = True
sc.render.bake.margin_type = "EXTEND"

try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dev in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dev
            prefs.get_devices()
            if any(d.type == dev for d in prefs.devices):
                for d in prefs.devices:
                    d.use = (d.type == dev)
                sc.cycles.device = "GPU"
                print(f"GPU_BAKE: {dev}", flush=True)
                break
        except Exception:
            pass
except Exception:
    pass


def new_bake_img(name, res):
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    im = bpy.data.images.new(name, width=res, height=res, alpha=False, float_buffer=True)
    im.colorspace_settings.name = "Non-Color"
    return im


def read_f32(img):
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    return buf.reshape(h, w, 4).copy()


def save_png(arr_rgb_f32, path, is_srgb=False):
    h, w, _ = arr_rgb_f32.shape
    a = np.clip(arr_rgb_f32, 0.0, 1.0)
    if is_srgb:
        a = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(np.maximum(a, 1e-8), 1.0 / 2.4) - 0.055)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(a, 0.0, 1.0)
    im = bpy.data.images.new("__TMP_SAVE__", width=w, height=h, alpha=False, float_buffer=False)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = str(path)
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def run_bake(obj, mats, img, bake_type="EMIT", samples=8, margin=12):
    sc.cycles.samples = samples
    sc.render.bake.margin = margin
    created = []
    for m in mats:
        nt = m.node_tree
        for n in nt.nodes:
            n.select = False
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = img
        tn.select = True
        nt.nodes.active = tn
        created.append((nt, tn))
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if bake_type == "NORMAL":
        sc.render.bake.normal_space = "TANGENT"
        sc.render.bake.normal_r = "POS_X"
        sc.render.bake.normal_g = "NEG_Y"  # DirectX -Y for UE5!
        sc.render.bake.normal_b = "POS_Z"
        bpy.ops.object.bake(type="NORMAL")
    else:
        bpy.ops.object.bake(type="EMIT")
    data = read_f32(img)
    for nt, tn in created:
        nt.nodes.remove(tn)
    return data


# ===========================================================================
# PART 1: Build clean non-overlapping bake duplicate of Main M249 (UV0 = 4096)
# ===========================================================================
src_mesh_obj = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.name != "M249_RearIron_BakeSource"][0]
bake_obj = src_mesh_obj.copy()
bake_obj.data = src_mesh_obj.data.copy()
bake_obj.name = "M249_MainBakeCopy"
bpy.context.scene.collection.objects.link(bake_obj)
bake_obj.modifiers.clear()
# Apply world transform so AO/Bevel radii are in exact meters!
bpy.ops.object.select_all(action="DESELECT")
bake_obj.select_set(True)
bpy.context.view_layer.objects.active = bake_obj
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

bme = bake_obj.data
b_slots = [m.name if m else "" for m in bme.materials]
# Exclude arms, belts, NewBox (identical UV to OldBox!), and RearIron (separate 2K UV!)
# Keep M249_OpticRiser so its AO/edge/region IDs bake cleanly too!
exclude_slots = {
    "Skin_UpperArm", "Skin_Forearm", "Skin_Hand",
    "FeedCase__OldBelt", "FeedLink__OldBelt", "FeedCopper__OldBelt",
    "FeedCase__NewBelt", "FeedLink__NewBelt", "FeedCopper__NewBelt",
    "M249_Surface__NewBox", "M249_Factory_RearIron",
}
excl_idx = {i for i, n in enumerate(b_slots) if n in exclude_slots}

bm = bmesh.new()
bm.from_mesh(bme)
del_f = [f for f in bm.faces if f.material_index in excl_idx]
bmesh.ops.delete(bm, geom=del_f, context="FACES")
bm.to_mesh(bme)
bm.free()
bme.uv_layers[0].active = True
bme.uv_layers[0].active_render = True

# Hide original mesh & rear iron during Main bake so they don't cast wrong shadows
src_mesh_obj.hide_render = True
rs_obj = bpy.data.objects["M249_RearIron_BakeSource"]
rs_obj.hide_render = True
bake_obj.hide_render = False
bake_obj.hide_viewport = False

# Map each remaining slot to its material category RGB for Region ID bake!
# R=1.0 -> Receiver/Cover/Riser/Charge/Dust/Trigger Parkerized Steel
# R=0.6 -> Barrel/Muzzle/Bipod/Carry Darker Ordnance Steel
# G=1.0 -> Matte Polymer (Handguard/Foregrip/RearGrip/Stock)
# B=1.0 -> USGI Olive-Drab 200-rd Ammo Box (OldBox)
SLOT_ID_COLOR = {}
for n in b_slots:
    if n in ("M249_Factory_Handguard", "M249_Factory_Foregrip", "M249_Factory_RearGrip", "M249_Factory_Stock"):
        SLOT_ID_COLOR[n] = (0.0, 1.0, 0.0)
    elif n in ("M249_Surface__OldBox",):
        SLOT_ID_COLOR[n] = (0.0, 0.0, 1.0)
    elif n in ("M249_Factory_Barrel", "M249_Factory_Muzzle", "M249_Bipod", "M249_Factory_Carry"):
        SLOT_ID_COLOR[n] = (0.60, 0.0, 0.0)
    else:
        SLOT_ID_COLOR[n] = (1.0, 0.0, 0.0)

def assign_single_emit_shader(obj, build_fn):
    m = bpy.data.materials.new("__BAKE_SINGLE__")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    build_fn(nt, em)
    orig_m = list(obj.data.materials)
    for i in range(len(obj.data.materials)):
        obj.data.materials[i] = m
    return m, orig_m

# 1A. Bake 4K Cycles AO — temporarily lift M249_OpticRiser +0.40m in Z so it casts ZERO ghost shadow
#     onto the exposed factory flat Picatinny rail while still baking clean self-AO for when an optic is mounted!
img4k = new_bake_img("BAKE_4K", 4096)
riser_si_b = b_slots.index("M249_OpticRiser")
riser_v_idx = {vi for p in bme.polygons if p.material_index == riser_si_b for vi in p.vertices}
for vi in riser_v_idx:
    bme.vertices[vi].co.z += 0.40
bme.update()

def build_ao(nt, em):
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 12
    ao.inputs["Distance"].default_value = 0.032
    nt.links.new(ao.outputs["AO"], em.inputs["Color"])

m_ao, orig_b_mats = assign_single_emit_shader(bake_obj, build_ao)
ao_data = run_bake(bake_obj, [m_ao], img4k, "EMIT", samples=6, margin=12)
save_png(ao_data[:, :, :3], BAKE_WORK / "bake_m249_ao_4k.png", is_srgb=False)
for vi in riser_v_idx:
    bme.vertices[vi].co.z -= 0.40
bme.update()
print(f"BAKED_4K_AO ({time.time()-t0:.1f}s)", flush=True)

# 1B. Bake 4K Cycles Bevel Edge Curvature Mask (tight mechanical edge highlights!)
def build_edge(nt, em):
    g = nt.nodes.new("ShaderNodeNewGeometry")
    bev = nt.nodes.new("ShaderNodeBevel")
    bev.samples = 4
    bev.inputs["Radius"].default_value = 0.0014
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    nt.links.new(g.outputs["Normal"], dot.inputs[0])
    nt.links.new(bev.outputs["Normal"], dot.inputs[1])
    sub = nt.nodes.new("ShaderNodeMath")
    sub.operation = "SUBTRACT"
    sub.inputs[0].default_value = 1.0
    nt.links.new(dot.outputs["Value"], sub.inputs[1])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 6.0
    mul.use_clamp = True
    nt.links.new(sub.outputs["Value"], mul.inputs[0])
    nt.links.new(mul.outputs["Value"], em.inputs["Color"])

m_ed, _ = assign_single_emit_shader(bake_obj, build_edge)
ed_data = run_bake(bake_obj, [m_ed], img4k, "EMIT", samples=4, margin=8)
save_png(ed_data[:, :, :3], BAKE_WORK / "bake_m249_edge_4k.png", is_srgb=False)
print(f"BAKED_4K_EDGE ({time.time()-t0:.1f}s)", flush=True)

# 1C. Bake 4K World-Y Gradient (for subtle barrel heat/soot near Y=0.58..0.79m!)
def build_wy(nt, em):
    g = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(g.outputs["Position"], sep.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -0.20
    mr.inputs["From Max"].default_value = 0.85
    mr.clamp = True
    nt.links.new(sep.outputs["Y"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], em.inputs["Color"])

m_wy, _ = assign_single_emit_shader(bake_obj, build_wy)
wy_data = run_bake(bake_obj, [m_wy], img4k, "EMIT", samples=1, margin=12)
save_png(wy_data[:, :, :3], BAKE_WORK / "bake_m249_world_y_4k.png", is_srgb=False)
print(f"BAKED_4K_WY ({time.time()-t0:.1f}s)", flush=True)

# 1D. Bake 4K Slot Region ID Mask
id_mats = []
for i, n in enumerate(b_slots):
    mc = bpy.data.materials.new(f"__ID_{i}__")
    mc.use_nodes = True
    nt = mc.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*SLOT_ID_COLOR[n], 1.0)
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    bme.materials[i] = mc
    id_mats.append(mc)

id_data = run_bake(bake_obj, id_mats, img4k, "EMIT", samples=1, margin=12)
save_png(id_data[:, :, :3], BAKE_WORK / "bake_m249_region_id_4k.png", is_srgb=False)
print(f"BAKED_4K_REGION_ID ({time.time()-t0:.1f}s)", flush=True)

# ===========================================================================
# PART 2: Bake Dedicated 2K PBR Textures for M249_Factory_RearIron!
#         Matches the exact PKM/M249 dry matte manganese-phosphate steel!
# ===========================================================================
bake_obj.hide_render = True
rs_obj.hide_render = False
rs_obj.hide_viewport = False

m_ri = bpy.data.materials.new("M_RearIron_BakeShader")
m_ri.use_nodes = True
nt = m_ri.node_tree; nt.nodes.clear()
out = nt.nodes.new("ShaderNodeOutputMaterial")
bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

geom = nt.nodes.new("ShaderNodeNewGeometry")
tc = nt.nodes.new("ShaderNodeTexCoord")
bev = nt.nodes.new("ShaderNodeBevel")
bev.samples = 4
bev.inputs["Radius"].default_value = 0.00055

dot = nt.nodes.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"
nt.links.new(geom.outputs["Normal"], dot.inputs[0])
nt.links.new(bev.outputs["Normal"], dot.inputs[1])
inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
nt.links.new(dot.outputs["Value"], inv.inputs[1])
amp = nt.nodes.new("ShaderNodeMath"); amp.operation = "MULTIPLY"; amp.inputs[1].default_value = 5.5
nt.links.new(inv.outputs["Value"], amp.inputs[0])

n_brk = nt.nodes.new("ShaderNodeTexNoise")
n_brk.inputs["Scale"].default_value = 95.0; n_brk.inputs["Detail"].default_value = 8.0; n_brk.inputs["Roughness"].default_value = 0.65
nt.links.new(tc.outputs["Object"], n_brk.inputs["Vector"])

edge_m = nt.nodes.new("ShaderNodeMath"); edge_m.operation = "MULTIPLY"
nt.links.new(amp.outputs["Value"], edge_m.inputs[0])
nt.links.new(n_brk.outputs["Fac"], edge_m.inputs[1])
edge_r = nt.nodes.new("ShaderNodeValToRGB")
edge_r.color_ramp.elements[0].position = 0.14; edge_r.color_ramp.elements[0].color = (0, 0, 0, 1)
edge_r.color_ramp.elements[1].position = 0.52; edge_r.color_ramp.elements[1].color = (1, 1, 1, 1)
nt.links.new(edge_m.outputs["Value"], edge_r.inputs["Fac"])

# Subtle sandblasted phosphate grain
n_gr = nt.nodes.new("ShaderNodeTexNoise")
n_gr.inputs["Scale"].default_value = 520.0; n_gr.inputs["Detail"].default_value = 10.0; n_gr.inputs["Roughness"].default_value = 0.72
nt.links.new(tc.outputs["Object"], n_gr.inputs["Vector"])

n_mac = nt.nodes.new("ShaderNodeTexNoise")
n_mac.inputs["Scale"].default_value = 35.0; n_mac.inputs["Detail"].default_value = 6.0; n_mac.inputs["Roughness"].default_value = 0.6
nt.links.new(tc.outputs["Object"], n_mac.inputs["Vector"])

# PKM-calibrated deep charcoal-slate manganese phosphate BaseColor (linear 0.022..0.042 -> sRGB 40..56!)
c_base = nt.nodes.new("ShaderNodeMix"); c_base.data_type = "RGBA"
c_base.inputs[6].default_value = (0.022, 0.023, 0.026, 1.0)
c_base.inputs[7].default_value = (0.042, 0.044, 0.048, 1.0)
nt.links.new(n_mac.outputs["Fac"], c_base.inputs[0])

c_edge = nt.nodes.new("ShaderNodeMix"); c_edge.data_type = "RGBA"
c_edge.inputs[7].default_value = (0.165, 0.170, 0.176, 1.0)
nt.links.new(edge_r.outputs["Color"], c_edge.inputs[0])
nt.links.new(c_base.outputs[2], c_edge.inputs[6])

ao_ri = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao_ri.samples = 10; ao_ri.inputs["Distance"].default_value = 0.014
ao_r = nt.nodes.new("ShaderNodeValToRGB")
ao_r.color_ramp.elements[0].position = 0.18; ao_r.color_ramp.elements[0].color = (0.34, 0.34, 0.34, 1)
ao_r.color_ramp.elements[1].position = 0.88; ao_r.color_ramp.elements[1].color = (1, 1, 1, 1)
nt.links.new(ao_ri.outputs["AO"], ao_r.inputs["Fac"])

c_ao = nt.nodes.new("ShaderNodeMix"); c_ao.data_type = "RGBA"; c_ao.blend_type = "MULTIPLY"; c_ao.inputs[0].default_value = 0.82
nt.links.new(c_edge.outputs[2], c_ao.inputs[6])
nt.links.new(ao_r.outputs["Color"], c_ao.inputs[7])
nt.links.new(c_ao.outputs[2], bsdf.inputs["Base Color"])

# Metallic: dry phosphate 0.80 -> worn edge 0.90 (NOT 1.0 wet mirror!)
m_mr = nt.nodes.new("ShaderNodeMapRange")
m_mr.inputs["To Min"].default_value = 0.80; m_mr.inputs["To Max"].default_value = 0.90
nt.links.new(edge_r.outputs["Color"], m_mr.inputs["Value"])
nt.links.new(m_mr.outputs["Result"], bsdf.inputs["Metallic"])

# Roughness: dry sandblasted matte 0.50..0.60 -> edge 0.38!
r_base = nt.nodes.new("ShaderNodeMapRange")
r_base.inputs["To Min"].default_value = 0.50; r_base.inputs["To Max"].default_value = 0.60
nt.links.new(n_mac.outputs["Fac"], r_base.inputs["Value"])
r_ed = nt.nodes.new("ShaderNodeMix"); r_ed.data_type = "FLOAT"; r_ed.inputs[3].default_value = 0.42
nt.links.new(edge_r.outputs["Color"], r_ed.inputs[0])
nt.links.new(r_base.outputs["Result"], r_ed.inputs[2])
nt.links.new(r_ed.outputs[0], bsdf.inputs["Roughness"])

bump = nt.nodes.new("ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.14; bump.inputs["Distance"].default_value = 0.00025
nt.links.new(n_gr.outputs["Fac"], bump.inputs["Height"])
nt.links.new(bev.outputs["Normal"], bump.inputs["Normal"])
nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

rs_obj.data.materials[0] = m_ri
img2k = new_bake_img("BAKE_2K", 2048)

# Bake RearIron NormalDX
nrm_ri = run_bake(rs_obj, [m_ri], img2k, "NORMAL", samples=12, margin=12)
save_png(nrm_ri[:, :, :3], TEX_OUT / "T_M249_26_RearIron_NormalDX_2K.png", is_srgb=False)

# Helper to emit-bake a BSDF input
def emit_bake_bsdf_pin(pin_name, samples=6):
    surf = out.inputs["Surface"]
    prev = surf.links[0].from_socket
    for lk in list(surf.links): nt.links.remove(lk)
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(bsdf.inputs[pin_name].links[0].from_socket, em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], surf)
    d = run_bake(rs_obj, [m_ri], img2k, "EMIT", samples=samples, margin=12)
    for lk in list(surf.links): nt.links.remove(lk)
    nt.nodes.remove(em)
    nt.links.new(prev, surf)
    return d

bc_ri = emit_bake_bsdf_pin("Base Color", samples=8)
rgh_ri = emit_bake_bsdf_pin("Roughness", samples=4)
met_ri = emit_bake_bsdf_pin("Metallic", samples=4)
# Bake raw AO for RearIron ORM.R
surf = out.inputs["Surface"]; prev = surf.links[0].from_socket
for lk in list(surf.links): nt.links.remove(lk)
em_ao = nt.nodes.new("ShaderNodeEmission")
nt.links.new(ao_ri.outputs["AO"], em_ao.inputs["Color"])
nt.links.new(em_ao.outputs["Emission"], surf)
ao_ri_d = run_bake(rs_obj, [m_ri], img2k, "EMIT", samples=8, margin=12)
for lk in list(surf.links): nt.links.remove(lk)
nt.nodes.remove(em_ao); nt.links.new(prev, surf)

orm_ri = np.stack([ao_ri_d[:, :, 0], rgh_ri[:, :, 0], met_ri[:, :, 0]], axis=-1)
save_png(bc_ri[:, :, :3], TEX_OUT / "T_M249_26_RearIron_BaseColor_2K.png", is_srgb=True)
save_png(orm_ri, TEX_OUT / "T_M249_26_RearIron_ORM_2K.png", is_srgb=False)
print(f"BAKED_2K_REARIRON_OK ({time.time()-t0:.1f}s)", flush=True)
