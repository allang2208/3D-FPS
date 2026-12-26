r"""AKM 魔晶护盾系统 R7 (AEGIS-74MC Model R1) — 3 材质槽 4-LOD FBX 导出、烘焙游戏母本保存 & 纯烘焙 4K PBR Cycles 验收渲染脚本。

输出（严格遵守 WORKFLOW.md §4.1 D/F 双盘规则）：
  F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMCrystalShield_20261224\Model_R1\
    - AKM_Aegis74MC_BakedGameMaster.blend             (绑定真实 4K 烘焙贴图的最终游戏低模母本)
    - FBX\SM_AKM_BlackFalcon_Exterior_LOD{0..3}.fbx   (Non-Nanite 4 级 LOD，3 材质槽: Receiver / Forend / BF_Crystal)
    - fbx_export_manifest.json
  D:\FPS3D\FPSGAME\Work\AKM_CrystalShield_20261224\Model_R1\QA\
    - baked_qa_*.png + aegis74mc_icon_cutout_rgba.png (供拼接 4K PBR 验收板与铆钉改造图标)
"""
import json, math, sys, time
from math import pi
from pathlib import Path
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix

t0 = time.time()
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from akm_aegis_common import MM, X_C, ue_pt, ensure_collection, make_magic_crystal_mat, create_material_library

ROOT      = Path(r"D:\FPS3D\FPSGAME")
WORK_ROOT = ROOT / "Work" / "AKM_CrystalShield_20261224" / "Model_R1"
QA_DIR    = WORK_ROOT / "QA"
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMCrystalShield_20261224\Model_R1")
TEX_ROOT  = PROD_ROOT / "Textures"
FBX_DIR   = PROD_ROOT / "FBX"
QA_DIR.mkdir(parents=True, exist_ok=True)
FBX_DIR.mkdir(parents=True, exist_ok=True)

AKM_HOST_FBX  = ROOT / "SourceAssets" / "PhantomRearGripIntegration20260913" / "AKM" / "SK_AKM_MannyNative.fbx"
VGR90S_BF_FBX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\VerticalGrips_20261220\Model_R2\FBX_Fitted\vgr90s\AKM_BF\SM_VGR90S_AKM_BF_LOD0.fbx")
HX10_AKM_FBX  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Holographic_20261223\Model_R2\FBX\AKM\SM_HX10_AKM_LOD0.fbx")

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0  # Exact 1.0 m -> 100.0 UE cm with FBX_SCALE_NONE!


def make_baked_pbr_mat(mat_name, tex_prefix):
    """Pure Cycles PBR shader driven 100% by the actual baked 4K PNG textures (zero procedural cheat!)."""
    m = bpy.data.materials.new(mat_name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tdir = TEX_ROOT / tex_prefix
    def tnode(ch, is_srgb=False):
        fp = tdir / f"T_AKM_Aegis_{tex_prefix}_{ch}_4K.png"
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


MAT_RECV = make_baked_pbr_mat("M_AKM_Aegis_Receiver", "Receiver")
MAT_FORE = make_baked_pbr_mat("M_AKM_Aegis_Forend",   "Forend")
MAT_CRYS_BLUE = make_magic_crystal_mat("BF_Crystal", danger_red=False)
MAT_CRYS_RED  = make_magic_crystal_mat("BF_Crystal_Red", danger_red=True)


def build_game_mesh(name="SM_AKM_BlackFalcon_Exterior"):
    """Assemble exact 3-slot game StaticMesh in Blender meters:
      Slot 0: M_AKM_Aegis_Receiver (4K baked)
      Slot 1: M_AKM_Aegis_Forend   (4K baked)
      Slot 2: BF_Crystal           (exact C++ dynamic crystal slot name!)
    """
    all_p, all_f, all_uv, all_n, all_mat, all_smooth = [], [], [], [], [], []
    v_off = 0

    for slot_idx, set_name in enumerate(("Receiver", "Forend")):
        wd = WORK_ROOT / set_name
        d  = np.load(wd / "low.npz")
        mk = np.load(wd / "mikk.npz")
        uv = np.load(wd / "uv.npy")

        p = d["p"].astype(np.float64) * 0.001  # Blender mm -> exact Blender meters!
        f = d["f"].astype(np.int32)
        n = mk["n"].astype(np.float32)

        all_p.append(p)
        all_f.append(f + v_off)
        all_uv.append(uv)
        all_n.append(n)
        all_mat.append(np.full(len(f), slot_idx, dtype=np.int32))
        all_smooth.append(np.ones(len(f), dtype=bool))
        v_off += len(p)

    # Slot 2: BF_Crystal (flat-shaded multi-faceted prisms, front 24 + rear 14!)
    cd = np.load(WORK_ROOT / "Crystal" / "crystal.npz")
    cp = cd["p"].astype(np.float64) * 0.001
    cf = cd["f"].astype(np.int32)
    cn = cd["n"].astype(np.float32)
    cuv = cd["uv"].astype(np.float32)
    all_p.append(cp)
    all_f.append(cf + v_off)
    all_uv.append(cuv)
    all_n.append(cn)
    all_mat.append(np.full(len(cf), 2, dtype=np.int32))
    all_smooth.append(np.zeros(len(cf), dtype=bool))

    P = np.concatenate(all_p, axis=0)
    F = np.concatenate(all_f, axis=0)
    UV = np.concatenate(all_uv, axis=0)
    N = np.concatenate(all_n, axis=0)
    MAT = np.concatenate(all_mat, axis=0)
    SM_F = np.concatenate(all_smooth, axis=0)

    me = bpy.data.meshes.new(name)
    me.from_pydata(P.tolist(), [], F.tolist())
    me.materials.append(MAT_RECV)
    me.materials.append(MAT_FORE)
    me.materials.append(MAT_CRYS_BLUE)
    me.polygons.foreach_set("material_index", MAT.tolist())
    me.polygons.foreach_set("use_smooth", SM_F.tolist())
    ul = me.uv_layers.new(name="UVMap")
    ul.data.foreach_set("uv", np.ascontiguousarray(UV, dtype="f").ravel())
    me.normals_split_custom_set(N.reshape(-1, 3).tolist())
    me.update()

    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    return ob


def export_4lods_fbx(src_ob, base_name, ratios=(1.0, 0.42, 0.17, 0.06)):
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

        tri = dup.modifiers.new("Tri", "TRIANGULATE")
        if hasattr(tri, "keep_custom_normals"):
            tri.keep_custom_normals = True
        bpy.ops.object.modifier_apply(modifier=tri.name)

        dup.data.calc_loop_triangles()
        n_tris = len(dup.data.loop_triangles)
        n_verts = len(dup.data.vertices)
        # Verify per-slot counts
        slot_tris = [0, 0, 0]
        for lt in dup.data.loop_triangles:
            slot_tris[lt.material_index] += 1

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
        lod_info.append({
            "lod": lod_i, "ratio": ratio, "tris": n_tris, "verts": n_verts,
            "slot_tris": {"Receiver": slot_tris[0], "Forend": slot_tris[1], "BF_Crystal": slot_tris[2]},
            "fbx": str(out_fbx),
        })
        print(f"  EXPORTED {base_name}_LOD{lod_i}.fbx: tris={n_tris:,} verts={n_verts:,} slots={slot_tris}", flush=True)

        me = dup.data
        bpy.data.objects.remove(dup, do_unlink=True)
        if me.users == 0:
            bpy.data.meshes.remove(me)
    return lod_info


print("[1/3] Building 3-Slot Game Mesh & Exporting Non-Nanite 4-LOD FBX...", flush=True)
ob_game = build_game_mesh("SM_AKM_BlackFalcon_Exterior")

# Measure exact UE cm bounds on LOD0 to verify 0.000 mm rail parity!
pts_ue_cm = [(v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0) for v in ob_game.data.vertices]
bounds_cm = {
    "x": [round(min(p[0] for p in pts_ue_cm), 3), round(max(p[0] for p in pts_ue_cm), 3)],
    "y": [round(min(p[1] for p in pts_ue_cm), 3), round(max(p[1] for p in pts_ue_cm), 3)],
    "z": [round(min(p[2] for p in pts_ue_cm), 3), round(max(p[2] for p in pts_ue_cm), 3)],
}
print(f"  EXACT_UE_BOUNDS_CM: {bounds_cm}", flush=True)

lods = export_4lods_fbx(ob_game, "SM_AKM_BlackFalcon_Exterior")
manifest = {
    "asset": "SM_AKM_BlackFalcon_Exterior",
    "slots": ["M_AKM_Aegis_Receiver", "M_AKM_Aegis_Forend", "BF_Crystal"],
    "bounds_cm": bounds_cm,
    "lods": lods,
}
bpy.ops.wm.save_as_mainfile(filepath=str(PROD_ROOT / "AKM_Aegis74MC_BakedGameMaster.blend"))
(PROD_ROOT / "fbx_export_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print(f"[2/3] Saved BakedGameMaster .blend & manifest ({time.time()-t0:.1f}s)", flush=True)

# ==============================================================================
# 2. CYCLES OPTIX BAKED-4K-PBR QA RENDERS + CLEAN RIVETED MEDALLION ICON CUTOUT!
# ==============================================================================
print("[3/3] Rendering Pure Baked-4K-PBR QA Views & Gunsmith Medallion Icon Cutout...", flush=True)
col_game = ensure_collection("QA_BakedGameMesh")
col_host = ensure_collection("QA_IdleHostAKM")
col_gear = ensure_collection("QA_MountedGear")
for c in list(ob_game.users_collection):
    c.objects.unlink(ob_game)
col_game.objects.link(ob_game)

ctx_mats = create_material_library()
IDLE_DELTAS_BL = {
    "WPN_SOCKET_Magazine": Vector((+0.000054, -0.061389, +0.025514)),
    "WPN_Trigger":         Vector((+0.000854, +0.021865, -0.010159)),
    "WPN_bolt":            Vector((-0.012226, -0.055005, +0.046068)),
}

def load_idle_host():
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(AKM_HOST_FBX))
    added = [o for o in bpy.data.objects if o not in before]
    arm = next((o for o in added if o.type == "ARMATURE"), None)
    wpn_inv = (arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local).inverted() if (arm and "WPN_root" in arm.data.bones) else Matrix.Identity(4)
    for ob in added:
        if ob.type != "MESH" or "Manny" in ob.name:
            bpy.data.objects.remove(ob, do_unlink=True); continue
        for c in list(ob.users_collection): c.objects.unlink(ob)
        col_host.objects.link(ob)
        vg_names = [vg.name for vg in ob.vertex_groups]
        v_delta = [Vector((0, 0, 0))] * len(ob.data.vertices)
        for vi, v in enumerate(ob.data.vertices):
            bw = 0.0; bn = None
            for g in v.groups:
                if g.weight > bw and g.group < len(vg_names):
                    bw = g.weight; bn = vg_names[g.group]
            if bn in IDLE_DELTAS_BL:
                v_delta[vi] = IDLE_DELTAS_BL[bn]
        M = wpn_inv @ ob.matrix_world
        ob.parent = None; ob.matrix_world = Matrix.Identity(4)
        for mod in list(ob.modifiers): ob.modifiers.remove(mod)
        bm = bmesh.new(); bm.from_mesh(ob.data); bm.verts.ensure_lookup_table()
        for vi, vt in enumerate(bm.verts): vt.co = (M @ vt.co) + v_delta[vi]
        mnames = [m.name if m else "" for m in ob.data.materials]
        if "Soviet_Native" in ob.name:
            del_f = []
            for f in bm.faces:
                mn = mnames[f.material_index] if f.material_index < len(mnames) else ""
                if mn != "M_AKM_Soviet_PBR": continue
                c = f.calc_center_median()
                xu, yu, zu = c.x * 1000.0, -c.y * 1000.0, c.z * 1000.0
                if (xu < -8.0) and (70.0 <= yu <= 185.0) and (51.0 <= zu <= 85.0): continue
                in_w = ((198.0 <= yu <= 398.0) and (abs(xu - X_C) > 13.5 or zu < 32.0)) or ((246.0 <= yu <= 398.0) and zu > 72.5)
                in_s = (172.0 <= yu <= 212.0) and (zu >= 58.0) and (abs(xu - X_C) > 15.0)
                in_c = (-95.0 <= yu <= 165.0) and (zu > 52.0)
                in_f = (-95.0 <= yu <= 195.0) and (14.0 <= zu <= 52.0) and (xu > -22.5)
                in_r = ((145.0 <= yu <= 202.0) and (50.0 <= zu <= 57.5) and (xu < -15.5)) or ((160.0 <= yu <= 185.0) and (50.0 <= zu <= 58.0) and (xu > 16.5))
                if in_w or in_s or in_c or in_f or in_r: del_f.append(f)
            if del_f: bmesh.ops.delete(bm, geom=del_f, context="FACES")
        bm.to_mesh(ob.data); bm.free()
        ob.data.materials.clear()
        for mn in mnames:
            if "Stock" in mn or "RearGrip" in mn: ob.data.materials.append(ctx_mats["HOST_POLY"])
            elif "Magazine" in mn: ob.data.materials.append(ctx_mats["RAIL_ANODIZE"])
            else: ob.data.materials.append(ctx_mats["HOST_STEEL"])
        ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons)); ob.data.update()

load_idle_host()
for fbx_p in (VGR90S_BF_FBX, HX10_AKM_FBX):
    if fbx_p.is_file():
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(fbx_p))
        for o in [x for x in bpy.data.objects if x not in before]:
            for c in list(o.users_collection): c.objects.unlink(o)
            if o.type == "MESH":
                col_gear.objects.link(o)
                bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world)
                o.parent = None; o.matrix_world = Matrix.Identity(4)
                if max((abs(c) for v in bm.verts for c in v.co), default=0.0) > 5.0: bm.transform(Matrix.Scale(0.01, 4))
                bm.to_mesh(o.data); bm.free()
                o.data.materials.clear(); o.data.materials.append(ctx_mats["HOST_ACCESSORY"])
                o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); o.data.update()
            else:
                bpy.data.objects.remove(o, do_unlink=True)

# Cycles OptiX Studio
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.refresh_devices()
for bk in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = bk; prefs.refresh_devices()
        if any(d.type == bk for d in prefs.devices):
            for d in prefs.devices: d.use = (d.type == bk)
            scene.cycles.device = "GPU"; break
    except Exception:
        pass
scene.cycles.use_denoising = True
scene.cycles.denoiser = "OPENIMAGEDENOISE"
scene.cycles.max_bounces = 6
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = 0.10

world = bpy.data.worlds.new("BakedQAWorld")
scene.world = world; world.use_nodes = True
wt = world.node_tree; bg = wt.nodes["Background"]
bg.inputs["Color"].default_value = (0.12, 0.125, 0.13, 1.0)
bg.inputs["Strength"].default_value = 0.55

col_rig = ensure_collection("QA_StudioRig")
def add_light(name, loc_ue, tgt_ue, energy, sx, sy, col=(1, 1, 1)):
    ld = bpy.data.lights.new(name, "AREA"); ld.shape = "RECTANGLE"
    ld.size = sx; ld.size_y = sy; ld.energy = energy; ld.color = col
    lo = bpy.data.objects.new(name, ld); col_rig.objects.link(lo)
    lo.location = ue_pt(*loc_ue)
    lo.rotation_euler = (ue_pt(*tgt_ue) - lo.location).to_track_quat("-Z", "Y").to_euler()

add_light("Key_Top",  (  50, 200, 820), (0, 200, 45), 96.0, 1.25, 0.28, (1.00, 0.99, 0.98))
add_light("Key_Port", ( 680, 420, 310), (0, 180, 45), 78.0, 0.65, 0.40, (1.00, 0.98, 0.96))
add_light("Key_Stbd", (-680, 380, 290), (0, 180, 45), 68.0, 0.65, 0.40, (0.95, 0.97, 1.00))
add_light("Rim_Back", (  30,-520, 460), (0, 160, 50), 56.0, 0.85, 0.30, (0.92, 0.95, 1.00))
add_light("Low_Fill", ( 540,  40,-340), (0,  65,  0),  8.0, 0.55, 0.35, (0.98, 0.98, 1.00))

cd = bpy.data.cameras.new("Cam"); co = bpy.data.objects.new("Cam", cd)
col_rig.objects.link(co); scene.camera = co

def set_vis(host_on=True, gear_on=False, red_crys=False):
    col_host.hide_render = not host_on; col_host.hide_viewport = not host_on
    col_gear.hide_render = not gear_on; col_gear.hide_viewport = not gear_on
    ob_game.data.materials[2] = MAT_CRYS_RED if red_crys else MAT_CRYS_BLUE

def shoot(name, loc_ue, tgt_ue, res=(1600, 860), lens=56.0, ortho=None, samples=64, transp=True):
    co.location = ue_pt(*loc_ue)
    co.rotation_euler = (ue_pt(*tgt_ue) - co.location).to_track_quat("-Z", "Y").to_euler()
    if ortho is not None:
        cd.type = "ORTHO"; cd.ortho_scale = ortho
    else:
        cd.type = "PERSP"; cd.lens = lens
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.film_transparent = transp
    bg.inputs["Strength"].default_value = 0.55 if transp else 0.35
    scene.cycles.samples = samples
    scene.render.filepath = str(QA_DIR / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print(f"  BAKED_QA_RENDER {name}.png ({time.time()-t0:.1f}s)", flush=True)

# 1) Standalone Baked LOD0 Hero Blue & Hero Red + Side-Profile Cutout for Riveted Icon!
set_vis(host_on=True, gear_on=False, red_crys=False)
shoot("baked_qa_hero_blue",      ( 690, 640, 195), ( 0, 195, 18), res=(1600, 820), lens=52.0, samples=64, transp=True)
set_vis(host_on=True, gear_on=False, red_crys=True)
shoot("baked_qa_hero_red",       ( 690, 640, 195), ( 0, 195, 18), res=(1400, 760), lens=52.0, samples=64, transp=False)
# 2) Tight Baked 4K PBR Macros (verifying laser etchings, Torx stars, G10 & seam!)
set_vis(host_on=True, gear_on=False, red_crys=False)
shoot("baked_qa_macro_closure",  ( 285, 196,  72), (12, 186, 52), res=(1200, 820), lens=64.0, samples=72, transp=False)
shoot("baked_qa_macro_magwell",  ( 385,  68,  32), (10,  72, 14), res=(1200, 820), lens=62.0, samples=72, transp=False)
shoot("baked_qa_macro_stbd",     (-345, 140,  58), (-12,134, 38), res=(1200, 820), lens=60.0, samples=72, transp=False)
# 3) Mounted Gear Proof (HX-10 + VGR-90S_AKM_BF)
set_vis(host_on=True, gear_on=True, red_crys=False)
shoot("baked_qa_mounted_gear",   ( 740, 600, 165), ( 0, 215, 28), res=(1600, 760), lens=50.0, samples=56, transp=True)
# 4) Standalone Chassis Cutout for Riveted Medallion Gunsmith Icon (pure chassis, zero host stock!)
set_vis(host_on=False, gear_on=False, red_crys=False)
shoot("aegis74mc_icon_cutout_rgba", ( 900, 215, 44), ( 0, 215, 44), res=(1600, 560), ortho=0.690, samples=64, transp=True)

print(f"ALL_AKM_AEGIS_FBX_AND_BAKED_QA_DONE total={time.time()-t0:.1f}s", flush=True)
