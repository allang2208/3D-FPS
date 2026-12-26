r"""M24 先进枪机系统 (ESR-24M Model R1) — 正式双变体 4-LOD FBX 导出、双独立枪托前壁裁齐 & 烘焙 4K PBR Cycles 验收渲染脚本。

输出（严格遵守 WORKFLOW.md §4.1 D/F 双盘规则）：
  F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M24AdvancedAction_20261224\Model_R1\
    - M24_ESR24M_BakedGameMaster.blend              (绑定真实 4K PBR 贴图的最终游戏低模母本)
    - FBX\SM_M24_m24_advanced_action_LOD{0..3}.fbx  (变体 A: 原厂托完整版, 4 级 LOD)
    - FBX\SM_M24_AdvancedFront_ForIndependentGrip_LOD{0..3}.fbx (变体 B: 独立托 Y=112.37 精切版, 4 级 LOD)
    - FBX\SM_M24_ReceiverStock_Advanced_LOD{0..3}.fbx           (骨架托冗余前壁裁齐至 Y=112.37, 4 级 LOD)
    - FBX\SM_M24_CarbonSpine_Advanced_LOD{0..3}.fbx             (玄脊碳纤托冗余前壁裁齐至 Y=112.37, 4 级 LOD)
    - fbx_export_manifest.json
  D:\FPS3D\FPSGAME\Work\M24AdvancedAction_20261224\Model_R1\QA\
    - baked_qa_*.png + esr24m_icon_cutout_rgba.png (供拼接 4K PBR 验收板与铆钉改造图标)
"""
import json, math, sys, time
from math import pi
from pathlib import Path
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix

t0 = time.time()
ROOT      = Path(r"D:\FPS3D\FPSGAME")
WORK_ROOT = ROOT / "Work" / "M24AdvancedAction_20261224" / "Model_R1"
QA_DIR    = WORK_ROOT / "QA"
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M24AdvancedAction_20261224\Model_R1")
TEX_ROOT  = PROD_ROOT / "Textures"
FBX_DIR   = PROD_ROOT / "FBX"
QA_DIR.mkdir(parents=True, exist_ok=True)
FBX_DIR.mkdir(parents=True, exist_ok=True)

# Real project read-only donor assets
FULLBODY_V3_BLEND = ROOT / "SourceAssets" / "M24AdvancedAction20261029" / "FullBodyV3" / "M24_AdvancedAction_FullBodyV3.blend"
BIPOD_V3_BLEND    = ROOT / "SourceAssets" / "M24AdvancedAction20261029" / "FullBodyV3" / "M24_AdvancedAction_BipodSeatV3.blend"
RECV_GRIP_BLEND   = ROOT / "SourceAssets" / "M24ReceiverGripRebuild20261031" / "M24_ReceiverGrip_Editable.blend"
NAT_STOCK_BLEND   = ROOT / "SourceAssets" / "M24NaturalStockRail20261106" / "M24_NaturalStock.blend"
SKEL_STOCK_FBX    = ROOT / "SourceAssets" / "M24ReceiverContinuityV220261031" / "Exports" / "SM_M24_ReceiverStock_Advanced.fbx"
FL01_M24_FBX      = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Flashlight_20261220\Model_R2\FBX\M24_advanced_action_1\SM_FL01_M24_advanced_action_1_LOD0.fbx")
ZM762S_FBX        = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperZhiming_20261223\Model_R1\FBX\SM_ZM762S_LOD0.fbx")

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0  # Exact 1.0 m -> 100.0 UE cm with FBX_SCALE_NONE!


def make_baked_pbr_mat(mat_name, tex_prefix):
    """Build pure Cycles PBR shader driven 100% by the actual baked 4K PNG textures (zero procedural cheat!)."""
    m = bpy.data.materials.new(mat_name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tdir = TEX_ROOT / tex_prefix
    def tnode(ch, is_srgb=False):
        fp = tdir / f"T_ESR24M_{tex_prefix}_{ch}_4K.png"
        im = bpy.data.images.load(str(fp), check_existing=True)
        im.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = im
        return tn

    t_bc  = tnode("BaseColor", True)
    t_ao  = tnode("AO", False)
    t_rgh = tnode("Roughness", False)
    t_met = tnode("Metallic", False)
    t_nrm = tnode("NormalGL", False)

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.85
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs[6])
    nt.links.new(t_ao.outputs["Color"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(t_rgh.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(t_met.outputs["Color"], bsdf.inputs["Metallic"])

    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.0
    nt.links.new(t_nrm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_simple_ctx_mat(name, rgb, met=0.8, rgh=0.42):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Metallic"].default_value = met
    bsdf.inputs["Roughness"].default_value = rgh
    return m


MAT_RECV = make_baked_pbr_mat("M_ESR24M_Receiver", "Receiver")
MAT_FORE = make_baked_pbr_mat("M_ESR24M_Forend",   "Forend")


def build_variant_mesh(name, drop_variant_a_only=False):
    """Assemble exact 2-slot game StaticMesh in Blender meters from baked Receiver & Forend NPZ + UV + MikkTSpace!"""
    all_p, all_f, all_uv, all_n, all_mat = [], [], [], [], []
    v_off = 0

    for slot_idx, set_name in enumerate(("Receiver", "Forend")):
        wd = WORK_ROOT / set_name
        d  = np.load(wd / "low.npz")
        mk = np.load(wd / "mikk.npz")
        uv = np.load(wd / "uv.npy")
        lm = json.loads((wd / "low_meta.json").read_text(encoding="utf-8"))

        p = d["p"].astype(np.float64) * 0.001  # mm -> exact Blender meters!
        f = d["f"].astype(np.int32)
        oi = d["i"].astype(np.int32)
        n = mk["n"].astype(np.float32)  # exact MikkTSpace per-loop normals (nf, 3, 3)

        if drop_variant_a_only and set_name == "Receiver":
            drop_oids = {idx for idx, r in enumerate(lm) if r.get("variant_a_only", 0)}
            keep_mask = np.array([int(x) not in drop_oids for x in oi], dtype=bool)
            f = f[keep_mask]
            uv = uv[keep_mask]
            n = n[keep_mask]

        # Compact vertex array
        used_v, inv = np.unique(f.ravel(), return_inverse=True)
        p_sub = p[used_v]
        f_sub = inv.reshape(-1, 3)

        all_p.append(p_sub)
        all_f.append(f_sub + v_off)
        all_uv.append(uv)
        all_n.append(n)
        all_mat.append(np.full(len(f_sub), slot_idx, dtype=np.int32))
        v_off += len(p_sub)

    P = np.concatenate(all_p, axis=0)
    F = np.concatenate(all_f, axis=0)
    UV = np.concatenate(all_uv, axis=0)
    N = np.concatenate(all_n, axis=0)
    MAT = np.concatenate(all_mat, axis=0)

    me = bpy.data.meshes.new(name)
    me.from_pydata(P.tolist(), [], F.tolist())
    me.materials.append(MAT_RECV)
    me.materials.append(MAT_FORE)
    me.polygons.foreach_set("material_index", MAT.tolist())
    me.polygons.foreach_set("use_smooth", [True] * len(F))
    ul = me.uv_layers.new(name="UVMap")
    ul.data.foreach_set("uv", np.ascontiguousarray(UV, dtype="f").ravel())
    me.normals_split_custom_set(N.reshape(-1, 3).tolist())
    me.update()

    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    return ob


def export_4lods_fbx(src_ob, base_name, ratios=(1.0, 0.38, 0.15, 0.06)):
    """Export LOD0 (verbatim exact MikkTSpace) + LOD1..LOD3 (UV/Material-delimited clean collapse) in UE 1:1 meters."""
    lod_info = []
    for lod_i, ratio in enumerate(ratios):
        dup = src_ob.copy()
        dup.data = src_ob.data.copy()
        dup.name = f"{base_name}_LOD{lod_i}"
        scene.collection.objects.link(dup)

        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup

        if lod_i > 0:
            dec = dup.modifiers.new("Dec", "DECIMATE")
            dec.decimate_type = "COLLAPSE"
            dec.ratio = ratio
            dec.use_collapse_triangulate = True
            dec.delimit = {"UV", "MATERIAL"}
            bpy.ops.object.modifier_apply(modifier=dec.name)

        # Ensure clean triangulation preserving custom normals (contract §2!)
        tri = dup.modifiers.new("Tri", "TRIANGULATE")
        if hasattr(tri, "keep_custom_normals"):
            tri.keep_custom_normals = True
        bpy.ops.object.modifier_apply(modifier=tri.name)

        dup.data.calc_loop_triangles()
        n_tris = len(dup.data.loop_triangles)
        n_verts = len(dup.data.vertices)
        out_fbx = FBX_DIR / f"{base_name}_LOD{lod_i}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"MESH"},
            axis_forward="-Y",
            axis_up="Z",
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            global_scale=1.0,
            bake_anim=False,
            use_mesh_modifiers=True,
            mesh_smooth_type="FACE",
            use_tspace=True,
            add_leaf_bones=False,
        )
        lod_info.append({"lod": lod_i, "ratio": ratio, "tris": n_tris, "verts": n_verts, "fbx": str(out_fbx)})
        print(f"  EXPORTED {base_name}_LOD{lod_i}.fbx: tris={n_tris:,} verts={n_verts:,}", flush=True)

        me = dup.data
        bpy.data.objects.remove(dup, do_unlink=True)
        if me.users == 0:
            bpy.data.meshes.remove(me)
    return lod_info


def trim_and_export_independent_stock(mode):
    """Trim redundant legacy front receiver walls (Y > 112.4 mm) and legacy lower trigger-guard loop
    (56 < Y <= 112.4, Z < 48.5 mm) off SM_M24_ReceiverStock_Advanced / SM_M24_CarbonSpine_Advanced
    so ALL 3 M24 stocks display 100% of our new ESR-24M sculpted receiver & Bezier trigger guard cleanly!
    """
    before = set(bpy.data.objects)
    if mode == "skeleton":
        bpy.ops.import_scene.fbx(filepath=str(SKEL_STOCK_FBX))
        added = [o for o in bpy.data.objects if o not in before]
        keep_obs = []
        for o in added:
            if o.type != "MESH" or o.name == "Cube":
                bpy.data.objects.remove(o, do_unlink=True)
                continue
            pts = [o.matrix_world @ v.co for v in o.data.vertices]
            # Drop the stray forward screws at Y = 251 mm completely!
            if min(p.y for p in pts) > 0.1124:
                bpy.data.objects.remove(o, do_unlink=True)
                continue
            keep_obs.append(o)
        bpy.ops.object.select_all(action="DESELECT")
        for o in keep_obs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = keep_obs[0]
        if len(keep_obs) > 1:
            bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        ob.name = "SM_M24_ReceiverStock_Advanced_Trimmed"
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        base_name = "SM_M24_ReceiverStock_Advanced"
        # Match exact live UE slot order: slot 0 = M24_NewReceiverMetal, slot 1 = SniperStock_MeshySurface
        # Check current material names and reorder if needed!
        mat_names = [m.name for m in ob.data.materials]
        if len(mat_names) == 2 and "SniperStock" in mat_names[0]:
            m0, m1 = ob.data.materials[0], ob.data.materials[1]
            ob.data.materials[0] = m1
            ob.data.materials[1] = m0
            for p in ob.data.polygons:
                p.material_index = 1 - p.material_index
    else:
        with bpy.data.libraries.load(str(NAT_STOCK_BLEND), link=False) as (src, dst):
            dst.objects = ["SM_M24_CarbonSpine_Advanced"]
        ob = dst.objects[0]
        scene.collection.objects.link(ob)
        ob.name = "SM_M24_CarbonSpine_Advanced_Trimmed"
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        base_name = "SM_M24_CarbonSpine_Advanced"
        # Ensure exact UE slot order: slot 0 = CS_Receiver, slot 1 = CS_Meshy
        mat_names = [m.name for m in ob.data.materials]
        if len(mat_names) == 2 and "Meshy" in mat_names[0]:
            m0, m1 = ob.data.materials[0], ob.data.materials[1]
            ob.data.materials[0] = m1
            ob.data.materials[1] = m0
            for p in ob.data.polygons:
                p.material_index = 1 - p.material_index

    # Clear stale custom normals & donor hide_render flags before bmesh edit, trim Y > 112.4 mm + old lower trigger guard loop!
    ob.hide_render = False
    ob.hide_viewport = False
    bpy.context.view_layer.objects.active = ob
    try:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    except Exception:
        pass
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    del_f = []
    for f in bm.faces:
        c = f.calc_center_median()
        if c.y > 0.1125:
            del_f.append(f)
        elif c.y > 0.0560 and c.z < 0.0485:
            del_f.append(f)
    if del_f:
        bmesh.ops.delete(bm, geom=del_f, context="FACES")
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

    # Preserve crisp stock silhouette across 4 LODs (downsampling high-poly Meshy stock cleanly!)
    lods = export_4lods_fbx(ob, base_name, ratios=(1.0, 0.38, 0.15, 0.05))
    return ob, lods


# ==============================================================================
# 1. BUILD & EXPORT ALL 4 PRODUCTION MESHES (16 FBX FILES = 4 ASSETS × 4 LODs!)
# ==============================================================================
print("[1/3] Building Dual-Variant ESR-24M Game Meshes & Exporting 4-LOD FBX...", flush=True)
ob_var_a = build_variant_mesh("SM_M24_m24_advanced_action", drop_variant_a_only=False)
ob_var_b = build_variant_mesh("SM_M24_AdvancedFront_ForIndependentGrip", drop_variant_a_only=True)

manifest = {"assets": {}}
manifest["assets"]["SM_M24_m24_advanced_action"] = export_4lods_fbx(ob_var_a, "SM_M24_m24_advanced_action")
manifest["assets"]["SM_M24_AdvancedFront_ForIndependentGrip"] = export_4lods_fbx(ob_var_b, "SM_M24_AdvancedFront_ForIndependentGrip")

print("[2/3] Trimming Independent Stocks (Skeleton & CarbonSpine) to Y=112.37 mm & Exporting 4-LOD FBX...", flush=True)
ob_skel_trim, manifest["assets"]["SM_M24_ReceiverStock_Advanced"] = trim_and_export_independent_stock("skeleton")
ob_carb_trim, manifest["assets"]["SM_M24_CarbonSpine_Advanced"]   = trim_and_export_independent_stock("carbon")

# Save clean Baked Game Master .blend on F: drive
bpy.ops.wm.save_as_mainfile(filepath=str(PROD_ROOT / "M24_ESR24M_BakedGameMaster.blend"))
(PROD_ROOT / "fbx_export_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print(f"SAVED_BAKED_GAME_MASTER ({time.time()-t0:.1f}s)", flush=True)

# ==============================================================================
# 2. CYCLES OPTIX BAKED-4K-PBR QA RENDERS + REAL-MODEL GUNSMITH ICON CUTOUT!
# ==============================================================================
print("[3/3] Rendering Baked 4K PBR QA Views & Riveted Icon Cutout...", flush=True)
col_va    = bpy.data.collections.new("QA_VariantA")
col_vb    = bpy.data.collections.new("QA_VariantB")
col_skel  = bpy.data.collections.new("QA_SkelTrimmed")
col_carb  = bpy.data.collections.new("QA_CarbTrimmed")
col_core  = bpy.data.collections.new("QA_M24Core")
col_fsk   = bpy.data.collections.new("QA_M24FactoryStock")
col_scope = bpy.data.collections.new("QA_M24Scope")
col_bipod = bpy.data.collections.new("QA_M24Bipod")
col_tac   = bpy.data.collections.new("QA_M24FL01")
col_muz   = bpy.data.collections.new("QA_M24ZM762S")
for c in (col_va, col_vb, col_skel, col_carb, col_core, col_fsk, col_scope, col_bipod, col_tac, col_muz):
    scene.collection.children.link(c)

def move_to(ob, dst_col):
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    dst_col.objects.link(ob)

move_to(ob_var_a, col_va)
move_to(ob_var_b, col_vb)
move_to(ob_skel_trim, col_skel)
move_to(ob_carb_trim, col_carb)

M_BARREL = make_simple_ctx_mat("QA_Barrel", (0.015, 0.016, 0.018), 0.90, 0.34)
M_BOLT   = make_simple_ctx_mat("QA_Bolt",   (0.320, 0.326, 0.335), 0.96, 0.22)
M_STOCK  = make_simple_ctx_mat("QA_Stock",  (0.013, 0.0135, 0.0145), 0.0, 0.72)
M_SCOPE  = make_simple_ctx_mat("QA_Scope",  (0.012, 0.0125, 0.0135), 0.80, 0.38)
M_GLASS  = make_simple_ctx_mat("QA_Glass",  (0.022, 0.120, 0.105), 0.88, 0.05)
M_SKEL_M = make_simple_ctx_mat("QA_SkelM",  (0.022, 0.023, 0.025), 0.72, 0.44)
M_CARB_M = make_simple_ctx_mat("QA_CarbM",  (0.018, 0.019, 0.021), 0.24, 0.38)
ob_skel_trim.data.materials.clear(); ob_skel_trim.data.materials.append(M_SKEL_M)
ob_carb_trim.data.materials.clear(); ob_carb_trim.data.materials.append(M_CARB_M)

def append_ref(blend_path, names, dst_col, mat=None):
    out = []
    with bpy.data.libraries.load(str(blend_path), link=False) as (s, d):
        d.objects = [n for n in names if n in s.objects]
    for ob in d.objects:
        if ob is None: continue
        dst_col.objects.link(ob)
        ob.hide_render = False
        if mat and ob.type == "MESH":
            ob.data.materials.clear(); ob.data.materials.append(mat)
        out.append(ob)
    return out

for ob in append_ref(FULLBODY_V3_BLEND, ["M24_base", "M24_bolt", "M24_boltrear", "M24_clip", "M24_trigger", "M24_cheekrest"], col_core):
    if ob.name == "M24_base":
        bm_a = bmesh.new(); bm_a.from_mesh(ob.data); bm_s = bm_a.copy()
        bmesh.ops.delete(bm_a, geom=[f for f in bm_a.faces if f.calc_center_median().y < 0.20], context="FACES")
        bm_a.to_mesh(ob.data); bm_a.free(); ob.data.materials.clear(); ob.data.materials.append(M_BARREL)
        bmesh.ops.delete(bm_s, geom=[f for f in bm_s.faces if f.calc_center_median().y >= 0.20], context="FACES")
        ms = bpy.data.meshes.new("QA_FactoryStock"); bm_s.to_mesh(ms); bm_s.free(); ms.materials.append(M_STOCK)
        col_fsk.objects.link(bpy.data.objects.new("QA_FactoryStock", ms))
    elif ob.name == "M24_cheekrest":
        move_to(ob, col_fsk); ob.data.materials.clear(); ob.data.materials.append(M_STOCK)
    elif ob.name in ("M24_bolt", "M24_boltrear"):
        ob.data.materials.clear(); ob.data.materials.append(M_BOLT)
    else:
        ob.data.materials.clear(); ob.data.materials.append(M_BARREL)

for ob in append_ref(FULLBODY_V3_BLEND, ["M24_MainScope_Lowpoly", "M24_ExtraScope_Lowpoly", "M24_ScopeGlass_Lowpoly", "M24_TopGlass_Lowpoly"], col_scope):
    ob.data.materials.clear(); ob.data.materials.append(M_GLASS if "Glass" in ob.name else M_SCOPE)
append_ref(BIPOD_V3_BLEND, ["M24_Bipod_SeatV3"], col_bipod, M_BARREL)
for grip_ob in append_ref(RECV_GRIP_BLEND, ["M24_PistolGrip_Default"], col_skel, M_STOCK):
    dup = grip_ob.copy(); dup.data = grip_ob.data.copy(); col_carb.objects.link(dup)

def imp_fbx_ref(fp, dst_col, mat, xf=None):
    if not fp.is_file(): return
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(fp))
    for o in set(bpy.data.objects) - before:
        if o.type == "MESH":
            move_to(o, dst_col)
            if xf is not None: o.matrix_world = xf @ o.matrix_world
            o.data.materials.clear(); o.data.materials.append(mat)
        else:
            bpy.data.objects.remove(o, do_unlink=True)

imp_fbx_ref(FL01_M24_FBX, col_tac, M_SCOPE)
imp_fbx_ref(ZM762S_FBX,   col_muz, M_BARREL, Matrix.Translation((0.0, 0.85107, 0.11391)) @ Matrix.Rotation(pi * 0.5, 4, "Z"))

# Cycles OptiX Studio
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.refresh_devices()
for bk in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = bk
        prefs.refresh_devices()
        if any(d.type == bk for d in prefs.devices):
            for d in prefs.devices: d.use = (d.type == bk)
            scene.cycles.device = "GPU"
            break
    except Exception:
        pass
scene.cycles.samples = 40
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.020
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 4
scene.cycles.use_auto_tile = True
scene.cycles.tile_size = 512
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Punchy"
scene.view_settings.exposure = 0.20

world = bpy.data.worlds.new("BakedQAStudio")
scene.world = world
world.use_nodes = True
wn, wl = world.node_tree.nodes, world.node_tree.links
wn.clear()
wo = wn.new("ShaderNodeOutputWorld"); bg = wn.new("ShaderNodeBackground")
bg.inputs["Color"].default_value = (0.14, 0.142, 0.148, 1.0)
bg.inputs["Strength"].default_value = 0.22
wl.new(bg.outputs[0], wo.inputs[0])

CTR = Vector((0.0, 0.34, 0.095))
def add_sb(name, off, energy, sx, sy, col=(1, 1, 1)):
    ld = bpy.data.lights.new(name, "AREA"); ld.shape = "RECTANGLE"
    ld.size, ld.size_y, ld.energy, ld.color = sx, sy, energy, col
    lo = bpy.data.objects.new(name, ld); scene.collection.objects.link(lo)
    lo.location = CTR + Vector(off)
    lo.rotation_euler = (CTR - lo.location).to_track_quat("-Z", "Y").to_euler()

add_sb("Key",   (-0.62,  0.52,  0.64), 140.0, 1.15, 0.32, (1.00, 0.985, 0.960))
add_sb("Rim",   ( 0.56,  0.74,  0.52), 100.0, 0.95, 0.26, (0.97, 0.985, 1.000))
add_sb("Fill",  ( 0.78, -0.35,  0.34),  42.0, 0.90, 0.55, (0.94, 0.955, 0.980))
add_sb("Top",   (-0.06,  0.14,  0.88),  52.0, 1.10, 0.28, (0.99, 0.990, 0.985))
add_sb("Under", (-0.35,  0.24, -0.45),  26.0, 0.90, 0.45, (0.92, 0.935, 0.960))

cd = bpy.data.cameras.new("Cam"); co = bpy.data.objects.new("Cam", cd)
scene.collection.objects.link(co); scene.camera = co

ALL_C = [col_va, col_vb, col_skel, col_carb, col_core, col_fsk, col_scope, col_bipod, col_tac, col_muz]
def set_vis(*act):
    aset = set(act)
    vl = bpy.context.view_layer.layer_collection
    for c in ALL_C:
        c.hide_render = (c not in aset)
        lc = vl.children.get(c.name)
        if lc: lc.exclude = (c not in aset)

def shoot(fname, loc, tgt, lens=62, res=(1600, 880), ortho=None, transp=True, bgs=None):
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.film_transparent = transp
    bg.inputs["Strength"].default_value = bgs if bgs is not None else (0.22 if transp else 0.70)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    if ortho is not None:
        cd.type = "ORTHO"; cd.ortho_scale = ortho
    else:
        cd.type = "PERSP"; cd.lens = lens
    scene.render.filepath = str(QA_DIR / f"{fname}.png")
    bpy.ops.render.render(write_still=True)
    print(f"  QA_RENDER {fname} ({time.time()-t0:.1f}s)", flush=True)

# Standalone Baked 4K PBR Hero & Macros
set_vis(col_va)
shoot("baked_qa_hero_port", (-0.760, 0.860, 0.280), (0.000, 0.315, 0.088), 64, (1600, 860))
shoot("baked_qa_macro_a",   ( 0.440, 0.125, 0.118), (0.000, 0.175, 0.062), 52, (1200, 800), transp=False, bgs=0.65)
shoot("baked_qa_macro_b",   (-0.365, 0.490, 0.140), (0.000, 0.365, 0.098), 62, (1200, 800), transp=False, bgs=0.65)
set_vis(col_va, col_core)
shoot("baked_qa_macro_c",   ( 0.285, 0.775, 0.188), (0.000, 0.560, 0.106), 66, (1200, 800), transp=False, bgs=0.65)

# Clean Side-Profile Cutout for Riveted Gunsmith Medallion Icon (matching existing body_m24_advanced_action.png orientation!)
set_vis(col_va)
shoot("esr24m_icon_cutout_rgba", (-1.100, 0.318, 0.090), (0.000, 0.318, 0.090), ortho=0.640, res=(1600, 620), transp=True)

# Full-Rifle 3-Stock Integration Verification (using ACTUAL Trimmed SkeletonStock & CarbonSpine!)
set_vis(col_va, col_core, col_fsk, col_scope, col_bipod, col_tac, col_muz)
shoot("baked_qa_rifle_factory",  ( 1.880, 0.560, 0.235), (0.000, 0.335, 0.108), 54, (1800, 680))
set_vis(col_vb, col_core, col_skel, col_scope, col_bipod, col_tac)
shoot("baked_qa_rifle_skeleton", (-1.680, 0.440, 0.215), (0.000, 0.230, 0.096), 54, (1700, 660))
set_vis(col_vb, col_core, col_carb, col_scope, col_bipod, col_tac, col_muz)
shoot("baked_qa_rifle_carbon",   (-1.900, 0.540, 0.230), (0.000, 0.335, 0.102), 54, (1800, 660))

print(f"ALL_ESR24M_FBX_AND_BAKED_QA_DONE total={time.time()-t0:.1f}s", flush=True)
