r"""Pass A — RTX 3080 Ti OPTIX GPU 4K Geometry & High-Poly Mask Baker for QJB-201:
Bakes 4096x4096 masks for ALL 4 non-overlapping PBR Texture Sets:
  1. Set A (Body: Receiver/Cover/Barrel/Handguard/Muzzle) -> ao, edge, id, wy
  2. Set B (Furniture: Type-20 Stock/Grip/40-rd Mag)      -> ao, edge, id, wpn_xyz
  3. Set C (150-rd Cordura Cloth Pouch)                   -> ao, edge, id, wpn_xyz + HP 79K->18K Selected-to-Active NormalDX!
  4. Set E (6 Auxiliary StaticMeshes shared atlas)        -> ao, edge, id
All intermediate masks written to D:\FPS3D\FPSGAME\Work\LMG201Upgrade_20261221\BakeMasks\.
"""
import os, time
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector, Matrix

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_20261221")
MASTER_BLEND = PROD_DIR / "LMG201_Master_R1.blend"
AUX_BLEND    = PROD_DIR / "LMG201_AuxParts_R1.blend"
BAKE_OUT     = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_20261221\BakeMasks")
BAKE_OUT.mkdir(parents=True, exist_ok=True)

RES = 4096
t0 = time.time()


def setup_cycles_optix():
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
    return sc


def new_img(name, res=RES):
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    im = bpy.data.images.new(name, width=res, height=res, alpha=False, float_buffer=True)
    im.colorspace_settings.name = "Non-Color"
    return im


def save_img_u8(img, path, also_npy=False):
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    rgba = np.clip(buf.reshape(h, w, 4), 0.0, 1.0)
    if also_npy:
        # Save full float16 top-down (matching PIL orientation) for sub-micron world-space procedural micro-detail!
        np.save(path.with_suffix(".npy"), rgba[::-1, :, :3].astype(np.float16))
    rgba[:, :, 3] = 1.0
    tmp = bpy.data.images.new("__SAVE__", width=w, height=h, alpha=False, float_buffer=False)
    tmp.colorspace_settings.name = "Non-Color"
    tmp.pixels.foreach_set(rgba.ravel())
    tmp.filepath_raw = str(path)
    tmp.file_format = "PNG"
    tmp.save()
    bpy.data.images.remove(tmp)
    print(f"  SAVED {path.name}{' (+npy)' if also_npy else ''} ({time.time()-t0:.1f}s)", flush=True)


def make_bake_mat(name, mode, attr_name="lmg_region_id", attr_div=5.0, ao_dist=0.032, bevel_r=0.0014, wpn_mat=None):
    """Build pure emission Cycles bake shader for AO, Bevel Curvature, RegionID, or WPN_root Position."""
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name])
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

    if mode == "AO":
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = 16
        ao.inputs["Distance"].default_value = ao_dist
        nt.links.new(ao.outputs["AO"], emit.inputs["Color"])
    elif mode == "EDGE":
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        bev = nt.nodes.new("ShaderNodeBevel")
        bev.samples = 8
        bev.inputs["Radius"].default_value = bevel_r
        dot = nt.nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        nt.links.new(geom.outputs["Normal"], dot.inputs[0])
        nt.links.new(bev.outputs["Normal"], dot.inputs[1])
        sub = nt.nodes.new("ShaderNodeMath")
        sub.operation = "SUBTRACT"
        sub.inputs[0].default_value = 1.0
        nt.links.new(dot.outputs["Value"], sub.inputs[1])
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = 9.0
        mul.use_clamp = True
        nt.links.new(sub.outputs["Value"], mul.inputs[0])
        nt.links.new(mul.outputs["Value"], emit.inputs["Color"])
    elif mode == "ID":
        at = nt.nodes.new("ShaderNodeAttribute")
        at.attribute_name = attr_name
        div = nt.nodes.new("ShaderNodeMath")
        div.operation = "DIVIDE"
        div.inputs[1].default_value = attr_div
        div.use_clamp = True
        nt.links.new(at.outputs["Fac"], div.inputs[0])
        nt.links.new(div.outputs["Value"], emit.inputs["Color"])
    elif mode == "WPN_XYZ":
        # Store normalized WPN_root local coordinates via pre-baked vertex color/attribute 'wpn_norm_xyz'!
        at = nt.nodes.new("ShaderNodeAttribute")
        at.attribute_name = "wpn_norm_xyz"
        nt.links.new(at.outputs["Color"], emit.inputs["Color"])
    elif mode == "NEUTRAL":
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m


def attach_wpn_norm_attr(obj, M_wpn_inv, box_min, box_max):
    """Store normalized WPN_root local (X,Y,Z) in [0..1] as POINT COLOR attribute 'wpn_norm_xyz' for seamless world-space 4K texturing."""
    me = obj.data
    if "wpn_norm_xyz" in me.color_attributes:
        me.color_attributes.remove(me.color_attributes["wpn_norm_xyz"])
    ca = me.color_attributes.new("wpn_norm_xyz", "FLOAT_COLOR", "POINT")
    bmin = np.array(box_min, dtype=np.float32)
    bspan = np.maximum(np.array(box_max, dtype=np.float32) - bmin, 1e-4)
    M_inv = M_wpn_inv @ obj.matrix_world
    cols = np.ones((len(me.vertices), 4), dtype=np.float32)
    for i, v in enumerate(me.vertices):
        p = M_inv @ v.co
        cols[i, 0] = np.clip((p.x - bmin[0]) / bspan[0], 0.0, 1.0)
        cols[i, 1] = np.clip((p.y - bmin[1]) / bspan[1], 0.0, 1.0)
        cols[i, 2] = np.clip((p.z - bmin[2]) / bspan[2], 0.0, 1.0)
    ca.data.foreach_set("color", cols.ravel())


def bake_single(sc, obj, mat, out_path, bake_type="EMIT", samples=8, margin=14, hp_obj=None, cage_extrusion=0.012, also_npy=False):
    # Hide every other object from render so only obj (and hp_obj) participates!
    for o in bpy.context.scene.objects:
        o.hide_render = (o != obj and o != hp_obj)
        o.hide_viewport = False
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    img = new_img("_bake_tmp", RES)
    nt = mat.node_tree
    for n in nt.nodes: n.select = False
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = img
    tn.select = True
    nt.nodes.active = tn

    sc.cycles.samples = samples
    sc.render.bake.margin = margin
    sc.render.bake.use_clear = True

    bpy.ops.object.select_all(action="DESELECT")
    if hp_obj is not None:
        sc.render.bake.use_selected_to_active = True
        sc.render.bake.cage_extrusion = cage_extrusion
        sc.render.bake.max_ray_distance = 0.025
        hp_obj.select_set(True)
    else:
        sc.render.bake.use_selected_to_active = False

    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    if bake_type == "NORMAL":
        sc.render.bake.normal_space = "TANGENT"
        sc.render.bake.normal_r = "POS_X"
        sc.render.bake.normal_g = "NEG_Y"  # DirectX -Y for UE 5.8!
        sc.render.bake.normal_b = "POS_Z"
        bpy.ops.object.bake(type="NORMAL")
    else:
        bpy.ops.object.bake(type="EMIT")

    sc.render.bake.use_selected_to_active = False
    save_img_u8(img, out_path, also_npy=also_npy)
    bpy.data.images.remove(img)


# ===========================================================================
# PART 1: BAKE SETS A, B, C FROM LMG201_Master_R1.blend
# ===========================================================================
print("=== Opening LMG201_Master_R1.blend ===", flush=True)
bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
sc = setup_cycles_optix()

bpy.context.view_layer.update()
arm = bpy.data.objects["SK_M4_Infima"]
M_wpn = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
assert abs(M_wpn.col[0].xyz.length - 1.0) < 1e-3, f"Bad M_wpn scale: {M_wpn.col[0].xyz.length}"
M_wpn_inv = M_wpn.inverted()

obj_a  = bpy.data.objects["Bake_SetA_Body"]
obj_b  = bpy.data.objects["Bake_SetB_Furniture"]
obj_c  = bpy.data.objects["Bake_SetC_ClothBox"]
obj_hp = bpy.data.objects["HP_OldBox_Cloth"]

# Attach normalized WPN_root position color attributes!
# Set A: X[-0.06, +0.06], Y[-0.78, +0.10], Z[-0.06, +0.10]
attach_wpn_norm_attr(obj_a, M_wpn_inv, (-0.06, -0.78, -0.06), (0.06, 0.10, 0.10))
# Set B: X[-0.03, +0.03], Y[-0.17, +0.34], Z[-0.19, +0.06]
attach_wpn_norm_attr(obj_b, M_wpn_inv, (-0.03, -0.17, -0.19), (0.03, 0.34, 0.06))
# Set C: X[-0.08, +0.09], Y[-0.18, -0.08], Z[-0.13, +0.00]
attach_wpn_norm_attr(obj_c, M_wpn_inv, (-0.08, -0.18, -0.13), (0.09, -0.08, 0.00))

m_ao   = make_bake_mat("_M_AO",   "AO",      ao_dist=0.032)
m_edge = make_bake_mat("_M_EDGE", "EDGE",    bevel_r=0.0014)
m_id5  = make_bake_mat("_M_ID5",  "ID",      attr_name="lmg_region_id", attr_div=5.0)
m_id4  = make_bake_mat("_M_ID4",  "ID",      attr_name="lmg_region_id", attr_div=4.0)
m_xyz  = make_bake_mat("_M_XYZ",  "WPN_XYZ")
m_neut = make_bake_mat("_M_NEUT", "NEUTRAL")

BAKE_SETS = set(os.environ.get("LMG_BAKE_SETS", "A,B,C,E").upper().split(","))

if "A" in BAKE_SETS:
    print("--- Baking Set A (Body 4K) ---", flush=True)
    bake_single(sc, obj_a, m_ao,   BAKE_OUT / "bake_body_ao_4k.png",   samples=16)
    bake_single(sc, obj_a, m_edge, BAKE_OUT / "bake_body_edge_4k.png", samples=12)
    bake_single(sc, obj_a, m_id5,  BAKE_OUT / "bake_body_id_4k.png",   samples=1, margin=16)
    bake_single(sc, obj_a, m_xyz,  BAKE_OUT / "bake_body_wpn_4k.png",  samples=1, margin=16)

if "B" in BAKE_SETS:
    print("--- Baking Set B (Furniture 4K) ---", flush=True)
    bake_single(sc, obj_b, m_ao,   BAKE_OUT / "bake_furn_ao_4k.png",   samples=16)
    bake_single(sc, obj_b, m_edge, BAKE_OUT / "bake_furn_edge_4k.png", samples=12)
    bake_single(sc, obj_b, m_id4,  BAKE_OUT / "bake_furn_id_4k.png",   samples=1, margin=16)
    bake_single(sc, obj_b, m_xyz,  BAKE_OUT / "bake_furn_wpn_4k.png",  samples=1, margin=16, also_npy=True)

if "C" in BAKE_SETS:
    print("--- Baking Set C (150-rd Cordura Cloth Pouch 4K + 79K High-Poly NormalDX!) ---", flush=True)
    bake_single(sc, obj_c, m_ao,   BAKE_OUT / "bake_cloth_ao_4k.png",   samples=16)
    bake_single(sc, obj_c, m_edge, BAKE_OUT / "bake_cloth_edge_4k.png", samples=12)
    bake_single(sc, obj_c, m_id4,  BAKE_OUT / "bake_cloth_id_4k.png",   samples=1, margin=16)
    bake_single(sc, obj_c, m_xyz,  BAKE_OUT / "bake_cloth_wpn_4k.png",  samples=1, margin=16, also_npy=True)
    obj_hp.data.materials.clear()
    obj_hp.data.materials.append(m_neut)
    bake_single(sc, obj_c, m_neut, BAKE_OUT / "bake_cloth_hp_nrm_4k.png", bake_type="NORMAL", samples=4, margin=16, hp_obj=obj_hp, cage_extrusion=0.014)
elif "C_WPN" in BAKE_SETS:
    print("--- Baking Set C float16 WPN XYZ only ---", flush=True)
    bake_single(sc, obj_c, m_xyz,  BAKE_OUT / "bake_cloth_wpn_4k.png",  samples=1, margin=16, also_npy=True)


# ===========================================================================
# PART 2: BAKE SET E (6 AUXILIARY STATICMESHES SHARED 4K ATLAS)
# ===========================================================================
if "E" not in BAKE_SETS:
    print("=== Skipping Set E ===", flush=True)
else:
    print("=== Opening LMG201_AuxParts_R1.blend ===", flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(AUX_BLEND))
    sc = setup_cycles_optix()

    aux_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    print(f"Found {len(aux_objs)} aux meshes: {[o.name for o in aux_objs]}", flush=True)

    m_ao   = make_bake_mat("_M_AO",   "AO",   ao_dist=0.026)
    m_edge = make_bake_mat("_M_EDGE", "EDGE", bevel_r=0.0010)
    m_id4  = make_bake_mat("_M_ID4",  "ID",   attr_name="aux_mat_id", attr_div=4.0)

    def bake_aux_multi(mat, out_path, samples=12, margin=12):
        img = new_img("_bake_aux", RES)
        nt = mat.node_tree
        for n in nt.nodes: n.select = False
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = img
        tn.select = True
        nt.nodes.active = tn
        sc.cycles.samples = samples
        sc.render.bake.margin = margin
        for idx, o in enumerate(aux_objs):
            for other in aux_objs:
                other.hide_render = (other != o)
            o.data.materials.clear()
            o.data.materials.append(mat)
            sc.render.bake.use_clear = (idx == 0)
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.bake(type="EMIT")
        save_img_u8(img, out_path)
        bpy.data.images.remove(img)

    print("--- Baking Set E (6 Aux Parts Shared 4K Atlas) ---", flush=True)
    bake_aux_multi(m_ao,   BAKE_OUT / "bake_aux_ao_4k.png",   samples=16, margin=10)
    bake_aux_multi(m_edge, BAKE_OUT / "bake_aux_edge_4k.png", samples=12, margin=10)
    bake_aux_multi(m_id4,  BAKE_OUT / "bake_aux_id_4k.png",   samples=1,  margin=12)

print(f"ALL_4K_BAKES_OK total={time.time()-t0:.1f}s")
