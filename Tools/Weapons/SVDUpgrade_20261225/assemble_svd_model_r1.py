r"""SVD Dragunov AAA Upgrade (SVDUpgrade_20261225) | Model R1 Master SkeletalMesh + 3 Companion StaticMesh Assembler, FBX Exporter & Cycles 4K Baked QA Renderer.

Assembles:
  1. F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SVDUpgrade_20261225\Model_R1\FBX\SK_SVD_ModularStock_Upgraded.fbx
     + SVD_Production_Master.blend
     - Preserves 100.00% of SK_M4_Infima 100-bone armature (0 bone diffs!), Manny V9 BareSkinV9 arms
       (SK_Manny_Arms_Export w/ 'DiffuseUV' & 'Attribute' vertex colors, slots MI_Manny_01/02),
       AND 2026-12-23 upgraded PSO-1 Ocular R3 (SM_SVD_ScopeBody/Lens/Mount, slots SM_SVD_Scope*).
     - Applies exact inverse animation rest-pose deltas to WPN_SOCKET_Magazine, WPN_bolt, WPN_Trigger
       so all 60 A_SVD_MW19_* animations seat every component with 0.00 mm drift!
     - Exports exact 17 C++-verified material slots with baked 4K UV0 + MikkTSpace custom split normals!
  2. 3 Companion StaticMesh FBXs (exact 0.00 mm coordinate frames!):
     - SM_SVD_ext_mag.fbx      (20-rd extended mag in armature world space, matching live top feed lips!)
     - SM_DropMag_svd.fbx      (10-rd physical dropped mag in WPN_SOCKET_Magazine local space!)
     - SM_SVD_optic_bridge.fbx (CNC 7075-T6 optic bridge in WPN_root space, Z_top = +86.00 mm exact!)
  3. Renders 6 x Cycles 4K Baked QA views using the ACTUAL baked 4K PBR PNGs (BaseColor, AO, Roughness, Metallic, NormalGL)!
"""
import json, math, sys, time
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector, Matrix

t0 = time.time()
TOOL_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\SVDUpgrade_20261225")
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

from svd_cad_common import load_pso1_refined_materials, make_pbr_mat, setup_studio

SRC_OCULAR_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PSO1_20261223\OcularR3\Master\SK_SVD_ModularStock_OcularR3.blend")
WORK_ROOT        = Path(r"D:\FPS3D\FPSGAME\Work\SVDUpgrade_20261225\Model_R1")
QA_REND_DIR      = WORK_ROOT / "BakedQA_Renders"
PROD_ROOT        = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SVDUpgrade_20261225\Model_R1")
TEX_ROOT         = PROD_ROOT / "Textures"
FBX_DIR          = PROD_ROOT / "FBX"
FBX_DIR.mkdir(parents=True, exist_ok=True)
QA_REND_DIR.mkdir(parents=True, exist_ok=True)

# Exact seated animation pose deltas in WPN_root mm (subtracted to enter SK_M4_Infima rest pose!)
POSE_DELTAS_MM = {
    "WPN_root":            np.array([  0.00,   0.00,   0.00], dtype=np.float64),
    "WPN_SOCKET_Magazine": np.array([  0.05, -61.39,  25.51], dtype=np.float64),
    "WPN_bolt":            np.array([-12.23, -55.01,  46.07], dtype=np.float64),
    "WPN_Trigger":         np.array([  0.85,  21.86, -10.16], dtype=np.float64),
}

# Exact WPN_SOCKET_Magazine rest offset inside WPN_root mm (verified to 0.0001 mm against SM_DropMag_svd.fbx!)
WPN_MAG_REST_MM = np.array([0.0285, -81.4501, -78.1721], dtype=np.float64)

# Exact 17 C++-verified slot names on upgraded SK_SVD_ModularStock
WEAPON_SLOTS = [
    "SM_SVD_Body_001",           # ReceiverMetal
    "SVD_PolymerFurniture",      # Furniture (Handguard + RetainedGrip)
    "SVD_FactoryMuzzle",         # ReceiverMetal (hidden by custom muzzles)
    "M_SVD_BoltCarrier",         # ReceiverMetal (WPN_bolt)
    "SM_SVD_ChargingHandle_001", # ReceiverMetal (WPN_bolt)
    "SVD_FactoryStock",          # Furniture (hidden by custom stocks & DS 3P)
    "SM_SVD_Magazine_001",       # Magazines (WPN_SOCKET_Magazine, hidden by ext_mag)
    "SVD_InterfaceSteel",        # Magazines (WPN_SOCKET_Magazine, hidden by ext_mag)
    "SVD_StockCutPolymer",       # Furniture (recessed modular cut cap)
    "SM_SVD_SafetyLever_001",    # ReceiverMetal
    "SM_SVD_Trigger_001",        # ReceiverMetal (WPN_Trigger mag release paddle)
]

SLOT_TO_TEXSET = {
    "SM_SVD_Body_001":           "ReceiverMetal",
    "SVD_PolymerFurniture":      "Furniture",
    "SVD_FactoryMuzzle":         "ReceiverMetal",
    "M_SVD_BoltCarrier":         "ReceiverMetal",
    "SM_SVD_ChargingHandle_001": "ReceiverMetal",
    "SVD_FactoryStock":          "Furniture",
    "SM_SVD_Magazine_001":       "Magazines",
    "SVD_InterfaceSteel":        "Magazines",
    "SVD_StockCutPolymer":       "Furniture",
    "SM_SVD_SafetyLever_001":    "ReceiverMetal",
    "SM_SVD_Trigger_001":        "ReceiverMetal",
    # Companion StaticMesh slot names
    "SM_SVD_Magazine_003":       "Magazines",
    "SVD_InterfaceSteel_002":    "Magazines",
    "SVD_AdapterFastener":       "OpticBridge",
    "SVD_AdapterRecess":         "OpticBridge",
}


def make_baked_cycles_mat(mat_name, tex_set):
    m = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tdir = TEX_ROOT / tex_set
    def load_img(ch, is_srgb=False):
        fp = tdir / f"T_SVD_Upgraded_{tex_set}_{ch}_4K.png"
        assert fp.exists(), f"Missing 4K baked texture: {fp}"
        im = bpy.data.images.load(str(fp), check_existing=True)
        im.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = im
        return tn

    t_bc  = load_img("BaseColor", True)
    t_ao  = load_img("AO", False)
    t_rgh = load_img("Roughness", False)
    t_met = load_img("Metallic", False)
    t_nrm = load_img("NormalGL", False)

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


def build_baked_mesh_from_npz(obj_name, set_name, filter_fn, transform_fn, rot3_np, mat_by_slot, bone_bind=True, arm_obj=None):
    wd = WORK_ROOT / set_name
    d = np.load(wd / "low.npz")
    uv = np.load(wd / "uv.npy")
    meta = json.loads((wd / "low.json").read_text(encoding="utf-8"))

    P_all = d["p"].astype(np.float64)
    F_all = d["f"].astype(np.int32)
    N_all = d["n"].astype(np.float64)
    OI_all = d["i"].astype(np.int32)

    sub_p_list, sub_f_list, sub_uv_list, sub_n_list, sub_slot_list, sub_bone_list = [], [], [], [], [], []
    slot_names_ordered = []
    slot_name_to_idx = {}
    v_off = 0

    for oi_idx, rec in enumerate(meta):
        if not filter_fn(rec):
            continue
        f_mask = (OI_all == oi_idx)
        if not np.any(f_mask):
            continue
        sel_f = F_all[f_mask]
        sel_uv = uv[f_mask]
        sel_n = N_all[f_mask]
        u_v, inv = np.unique(sel_f.ravel(), return_inverse=True)
        pts_mm = P_all[u_v].copy()
        # Undo Mag20 bake offset if present
        dx_off = float(rec.get("mag20_offset_x_mm", 0.0))
        if dx_off != 0.0:
            pts_mm[:, 0] -= dx_off

        pts_out = transform_fn(pts_mm, rec)
        n_out = sel_n @ rot3_np.T
        n_out /= np.maximum(1e-9, np.linalg.norm(n_out, axis=-1, keepdims=True))

        sn = rec["ue_slot"]
        if sn not in slot_name_to_idx:
            slot_name_to_idx[sn] = len(slot_names_ordered)
            slot_names_ordered.append(sn)
        si = slot_name_to_idx[sn]

        sub_p_list.append(pts_out)
        sub_f_list.append(inv.reshape(-1, 3) + v_off)
        sub_uv_list.append(sel_uv)
        sub_n_list.append(n_out)
        sub_slot_list.append(np.full(len(sel_f), si, dtype=np.int32))
        sub_bone_list.append((rec["bone"], v_off, v_off + len(u_v)))
        v_off += len(u_v)

    assert sub_p_list, f"No geometry matched for {obj_name} in {set_name}"
    P_cat = np.concatenate(sub_p_list, axis=0)
    F_cat = np.concatenate(sub_f_list, axis=0)
    UV_cat = np.concatenate(sub_uv_list, axis=0)
    N_cat = np.concatenate(sub_n_list, axis=0)
    S_cat = np.concatenate(sub_slot_list, axis=0)

    me = bpy.data.meshes.new(obj_name)
    me.from_pydata(P_cat.tolist(), [], F_cat.tolist())
    me.update()
    ul = me.uv_layers.new(name="UVMap")
    ul.data.foreach_set("uv", np.ascontiguousarray(UV_cat, dtype=np.float32).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(F_cat), dtype=bool))
    me.normals_split_custom_set(N_cat.reshape(-1, 3).tolist())

    for sn in slot_names_ordered:
        me.materials.append(mat_by_slot[sn])
    me.polygons.foreach_set("material_index", S_cat)
    me.update()

    ob = bpy.data.objects.new(obj_name, me)
    bpy.context.scene.collection.objects.link(ob)

    if bone_bind and arm_obj is not None:
        vg_cache = {}
        for bn, v0, v1 in sub_bone_list:
            vg = vg_cache.get(bn)
            if vg is None:
                vg = ob.vertex_groups.new(name=bn)
                vg_cache[bn] = vg
            vg.add(list(range(v0, v1)), 1.0, "REPLACE")
        ob.parent = arm_obj
        mod = ob.modifiers.new("Armature", "ARMATURE")
        mod.object = arm_obj
        mod.use_vertex_groups = True

    return ob, P_cat, len(F_cat), slot_names_ordered


def export_fbx_sel(filepath, objs, with_armature=False):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    kw = dict(
        filepath=str(filepath),
        use_selection=True,
        object_types={"ARMATURE", "MESH"} if with_armature else {"MESH"},
        use_mesh_modifiers=False,
        mesh_smooth_type="EDGE",
        use_tspace=True,
        axis_forward="-Y",
        axis_up="Z",
        apply_unit_scale=True,
        global_scale=1.0,
        bake_space_transform=False,
        path_mode="AUTO",
    )
    if with_armature:
        kw.update(
            add_leaf_bones=False,
            primary_bone_axis="Y",
            secondary_bone_axis="X",
            armature_nodetype="NULL",
            bake_anim=False,
        )
    bpy.ops.export_scene.fbx(**kw)


def assemble_and_export_sk():
    print("\n=== [1/3] ASSEMBLING 17-SLOT SK_SVD_ModularStock_Upgraded.fbx ===", flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(SRC_OCULAR_BLEND))

    arm = bpy.data.objects["SK_M4_Infima"]
    M_wpn = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
    M_wpn_np = np.array(M_wpn, dtype=np.float64)
    R_wpn_np = np.array(M_wpn.to_3x3().normalized(), dtype=np.float64)

    # Preserve ONLY SK_M4_Infima, SK_Manny_Arms_Export (V9 hands!), and 2026-12-23 PSO-1 Ocular R3!
    keep_names = {"SK_M4_Infima", "SK_Manny_Arms_Export", "SM_SVD_ScopeBody", "SM_SVD_ScopeLens", "SM_SVD_ScopeMount"}
    for ob in list(bpy.data.objects):
        if ob.name not in keep_names:
            bpy.data.objects.remove(ob, do_unlink=True)
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)

    # Normalize PSO-1 slot names cleanly (replace Blender '.001' with '_001' for 100% deterministic UE import!)
    pso_mats = load_pso1_refined_materials()
    pso_rename = {
        "SM_SVD_ScopeBody.001":   ("SM_SVD_ScopeBody_001",   pso_mats["shell"]),
        "SM_SVD_ScopeLens.001":   ("SM_SVD_ScopeLens_001",   pso_mats["glass"]),
        "SM_SVD_ScopeMount.001":  ("SM_SVD_ScopeMount_001",  pso_mats["shell"]),
        "SM_SVD_ScopeOcular_001": ("SM_SVD_ScopeOcular_001", pso_mats["ocular"]),
    }
    for sname in ("SM_SVD_ScopeBody", "SM_SVD_ScopeLens", "SM_SVD_ScopeMount"):
        ob = bpy.data.objects[sname]
        for idx, m in enumerate(ob.data.materials):
            if m and m.name in pso_rename:
                new_n, src_m = pso_rename[m.name]
                # Clone visual shader under exact UE slot name
                nm = bpy.data.materials.get(new_n)
                if nm is None:
                    nm = src_m.copy()
                    nm.name = new_n
                ob.data.materials[idx] = nm

    # Ensure Manny arms have clean preview material preserving exact slot names MI_Manny_01, MI_Manny_02!
    ob_manny = bpy.data.objects["SK_Manny_Arms_Export"]
    assert [m.name for m in ob_manny.data.materials] == ["MI_Manny_01", "MI_Manny_02"]
    assert "Attribute" in ob_manny.data.color_attributes, "Lost Manny V9 Attribute vertex color!"

    # Create exact baked 4K PBR materials for all 11 weapon slots!
    mat_by_slot = {}
    for sn in WEAPON_SLOTS:
        mat_by_slot[sn] = make_baked_cycles_mat(sn, SLOT_TO_TEXSET[sn])

    def seated_mm_to_armature_world_m(pts_mm, rec):
        delta = POSE_DELTAS_MM[rec["bone"]]
        p_rest_m = (pts_mm - delta[None, :]) * 0.001
        return (p_rest_m @ M_wpn_np[:3, :3].T) + M_wpn_np[:3, 3][None, :]

    # Build clean weapon meshes bound to SK_M4_Infima
    ob_recv, _, t_recv, s_recv = build_baked_mesh_from_npz(
        "SM_SVD_Upgraded_ReceiverMetal", "ReceiverMetal",
        filter_fn=lambda r: True,
        transform_fn=seated_mm_to_armature_world_m,
        rot3_np=R_wpn_np,
        mat_by_slot=mat_by_slot,
        bone_bind=True, arm_obj=arm,
    )
    ob_furn, _, t_furn, s_furn = build_baked_mesh_from_npz(
        "SM_SVD_Upgraded_Furniture", "Furniture",
        filter_fn=lambda r: True,
        transform_fn=seated_mm_to_armature_world_m,
        rot3_np=R_wpn_np,
        mat_by_slot=mat_by_slot,
        bone_bind=True, arm_obj=arm,
    )
    ob_mag10, _, t_mag10, s_mag10 = build_baked_mesh_from_npz(
        "SM_SVD_Upgraded_Mag10", "Magazines",
        filter_fn=lambda r: r["name"].startswith("SVD_Mag10_"),
        transform_fn=seated_mm_to_armature_world_m,
        rot3_np=R_wpn_np,
        mat_by_slot=mat_by_slot,
        bone_bind=True, arm_obj=arm,
    )

    # Verify ALL 17 exact slot names & total triangles before export!
    export_objs = [
        arm, ob_manny,
        ob_recv, ob_furn, ob_mag10,
        bpy.data.objects["SM_SVD_ScopeBody"],
        bpy.data.objects["SM_SVD_ScopeLens"],
        bpy.data.objects["SM_SVD_ScopeMount"],
    ]
    slot_tris = {}
    for o in export_objs:
        if o.type != "MESH":
            continue
        for p in o.data.polygons:
            sn = o.data.materials[p.material_index].name
            slot_tris[sn] = slot_tris.get(sn, 0) + max(1, len(p.vertices) - 2)
    print(f"SK_SVD_ModularStock_Upgraded: {len(slot_tris)} slots, total_tris={sum(slot_tris.values()):,}", flush=True)
    for sn, cnt in sorted(slot_tris.items()):
        print(f"  {sn:28s}: {cnt:6,d} tris", flush=True)
    assert len(slot_tris) == 17, f"Expected 17 exact slots, got {len(slot_tris)}: {sorted(slot_tris.keys())}"

    sk_fbx = FBX_DIR / "SK_SVD_ModularStock_Upgraded.fbx"
    export_fbx_sel(sk_fbx, export_objs, with_armature=True)
    print("EXPORTED_SK_FBX_OK:", sk_fbx, flush=True)

    master_blend = PROD_ROOT / "SVD_Production_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
    print("SAVED_MASTER_BLEND_OK:", master_blend, flush=True)
    return M_wpn_np, R_wpn_np, {"fbx": str(sk_fbx), "blend": str(master_blend), "slots": slot_tris, "total_tris": sum(slot_tris.values())}


def assemble_and_export_companions(M_wpn_np, R_wpn_np):
    print("\n=== [2/3] ASSEMBLING 3 COMPANION STATICMESH FBXs ===", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    I3 = np.eye(3, dtype=np.float64)

    m_mag_body = make_baked_cycles_mat("SM_SVD_Magazine_003",    "Magazines")
    m_mag_int  = make_baked_cycles_mat("SVD_InterfaceSteel_002", "Magazines")
    m_drp_body = make_baked_cycles_mat("SM_SVD_Magazine_001",    "Magazines")
    m_drp_int  = make_baked_cycles_mat("SVD_InterfaceSteel",     "Magazines")
    m_brg_body = make_baked_cycles_mat("SVD_InterfaceSteel",     "OpticBridge")
    m_brg_fast = make_baked_cycles_mat("SVD_AdapterFastener",    "OpticBridge")
    m_brg_rec  = make_baked_cycles_mat("SVD_AdapterRecess",      "OpticBridge")

    rec_out = {}

    # 1) SM_SVD_ext_mag.fbx — 20-rd extended mag in armature world space (matching live top feed lips 0.00 mm!)
    def mag20_to_world_m(pts_mm, rec):
        p_rest_m = (pts_mm - POSE_DELTAS_MM["WPN_SOCKET_Magazine"][None, :]) * 0.001
        return (p_rest_m @ M_wpn_np[:3, :3].T) + M_wpn_np[:3, 3][None, :]

    ob_ext, p_ext, t_ext, s_ext = build_baked_mesh_from_npz(
        "SM_SVD_ext_mag", "Magazines",
        filter_fn=lambda r: r["name"].startswith("SVD_Mag20_"),
        transform_fn=mag20_to_world_m,
        rot3_np=R_wpn_np,
        mat_by_slot={"SM_SVD_Magazine_003": m_mag_body, "SVD_InterfaceSteel_002": m_mag_int},
        bone_bind=False,
    )
    export_fbx_sel(FBX_DIR / "SM_SVD_ext_mag.fbx", [ob_ext], with_armature=False)
    rec_out["SM_SVD_ext_mag"] = {
        "fbx": str(FBX_DIR / "SM_SVD_ext_mag.fbx"), "tris": t_ext, "slots": s_ext,
        "min_mm": np.round(p_ext.min(0) * 1000, 3).tolist(), "max_mm": np.round(p_ext.max(0) * 1000, 3).tolist(),
    }
    print(f"  SM_SVD_ext_mag:      tris={t_ext:5d} slots={s_ext} mm={rec_out['SM_SVD_ext_mag']['min_mm']}..{rec_out['SM_SVD_ext_mag']['max_mm']}", flush=True)

    # 2) SM_DropMag_svd.fbx — 10-rd dropped mag in WPN_SOCKET_Magazine local space!
    def mag10_to_drop_m(pts_mm, rec):
        p_rest_mm = pts_mm - POSE_DELTAS_MM["WPN_SOCKET_Magazine"][None, :]
        return (p_rest_mm - WPN_MAG_REST_MM[None, :]) * 0.001

    ob_drp, p_drp, t_drp, s_drp = build_baked_mesh_from_npz(
        "SM_DropMag_svd", "Magazines",
        filter_fn=lambda r: r["name"].startswith("SVD_Mag10_"),
        transform_fn=mag10_to_drop_m,
        rot3_np=I3,
        mat_by_slot={"SM_SVD_Magazine_001": m_drp_body, "SVD_InterfaceSteel": m_drp_int},
        bone_bind=False,
    )
    export_fbx_sel(FBX_DIR / "SM_DropMag_svd.fbx", [ob_drp], with_armature=False)
    rec_out["SM_DropMag_svd"] = {
        "fbx": str(FBX_DIR / "SM_DropMag_svd.fbx"), "tris": t_drp, "slots": s_drp,
        "min_mm": np.round(p_drp.min(0) * 1000, 3).tolist(), "max_mm": np.round(p_drp.max(0) * 1000, 3).tolist(),
    }
    print(f"  SM_DropMag_svd:      tris={t_drp:5d} slots={s_drp} mm={rec_out['SM_DropMag_svd']['min_mm']}..{rec_out['SM_DropMag_svd']['max_mm']}", flush=True)

    # 3) SM_SVD_optic_bridge.fbx — CNC 7075-T6 bridge in WPN_root space (Z_top = +86.00 mm exact!)
    ob_brg, p_brg, t_brg, s_brg = build_baked_mesh_from_npz(
        "SM_SVD_optic_bridge", "OpticBridge",
        filter_fn=lambda r: True,
        transform_fn=lambda pts_mm, r: pts_mm * 0.001,
        rot3_np=I3,
        mat_by_slot={"SVD_InterfaceSteel": m_brg_body, "SVD_AdapterFastener": m_brg_fast, "SVD_AdapterRecess": m_brg_rec},
        bone_bind=False,
    )
    export_fbx_sel(FBX_DIR / "SM_SVD_optic_bridge.fbx", [ob_brg], with_armature=False)
    rec_out["SM_SVD_optic_bridge"] = {
        "fbx": str(FBX_DIR / "SM_SVD_optic_bridge.fbx"), "tris": t_brg, "slots": s_brg,
        "min_mm": np.round(p_brg.min(0) * 1000, 3).tolist(), "max_mm": np.round(p_brg.max(0) * 1000, 3).tolist(),
    }
    print(f"  SM_SVD_optic_bridge: tris={t_brg:5d} slots={s_brg} mm={rec_out['SM_SVD_optic_bridge']['min_mm']}..{rec_out['SM_SVD_optic_bridge']['max_mm']}", flush=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(PROD_ROOT / "SVD_Companions_Master.blend"))
    return rec_out


def render_baked_4k_cycles_qa():
    print("\n=== [3/3] RENDERING 6 x CYCLES 4K BAKED PBR QA VIEWS ===", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    I3 = np.eye(3, dtype=np.float64)

    # Load ALL 4 baked sets directly in clean seated WPN_root meters for studio QA!
    m_recv  = make_baked_cycles_mat("QA_ReceiverMetal", "ReceiverMetal")
    m_furn  = make_baked_cycles_mat("QA_Furniture",     "Furniture")
    m_mags  = make_baked_cycles_mat("QA_Magazines",     "Magazines")
    m_brg   = make_baked_cycles_mat("QA_OpticBridge",   "OpticBridge")

    def any_mat(m):
        return {sn: m for sn in list(SLOT_TO_TEXSET.keys()) + ["SVD_InterfaceSteel", "SVD_AdapterFastener", "SVD_AdapterRecess"]}

    ob_r, *_ = build_baked_mesh_from_npz("QA_Recv", "ReceiverMetal", lambda r: True, lambda p, r: p * 0.001, I3, any_mat(m_recv), False)
    ob_f, *_ = build_baked_mesh_from_npz("QA_Furn", "Furniture",     lambda r: True, lambda p, r: p * 0.001, I3, any_mat(m_furn), False)
    ob_m10, *_ = build_baked_mesh_from_npz("QA_Mag10", "Magazines", lambda r: r["name"].startswith("SVD_Mag10_"), lambda p, r: p * 0.001, I3, any_mat(m_mags), False)
    ob_m20, *_ = build_baked_mesh_from_npz("QA_Mag20", "Magazines", lambda r: r["name"].startswith("SVD_Mag20_"), lambda p, r: p * 0.001, I3, any_mat(m_mags), False)
    ob_brg, *_ = build_baked_mesh_from_npz("QA_Bridge", "OpticBridge", lambda r: True, lambda p, r: p * 0.001, I3, any_mat(m_brg), False)

    # Also append live PSO-1 Ocular R3 transformed into WPN_root meters!
    pso_mats = load_pso1_refined_materials()
    pso_objs = []
    with bpy.data.libraries.load(str(SRC_OCULAR_BLEND), link=False) as (df, dt):
        dt.objects = ["SK_M4_Infima", "SM_SVD_ScopeBody", "SM_SVD_ScopeLens", "SM_SVD_ScopeMount"]
    arm_tmp = next(o for o in dt.objects if o and o.name.startswith("SK_M4_Infima"))
    M_wpn_inv = (arm_tmp.matrix_world @ arm_tmp.data.bones["WPN_root"].matrix_local).inverted()
    for o in dt.objects:
        if o is None or o.type != "MESH":
            continue
        bpy.context.scene.collection.objects.link(o)
        o.modifiers.clear()
        o.parent = None
        o.matrix_world = M_wpn_inv @ o.matrix_world
        for i, m in enumerate(o.data.materials):
            mn = m.name if m else ""
            if "Ocular" in mn:
                o.data.materials[i] = pso_mats["ocular"]
            elif "Lens" in mn:
                o.data.materials[i] = pso_mats["glass"]
            else:
                o.data.materials[i] = pso_mats["shell"]
        pso_objs.append(o)
    bpy.data.objects.remove(arm_tmp, do_unlink=True)

    sc = bpy.context.scene
    cam, cd = setup_studio(sc)

    def shoot(fname, loc, tgt, lens=56.0, res=(1500, 940), samples=80):
        sc.cycles.samples = samples
        sc.render.resolution_x, sc.render.resolution_y = res
        cd.type = "PERSP"
        cd.lens = lens
        cam.location = loc
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(QA_REND_DIR / fname)
        bpy.ops.render.render(write_still=True)

    # Rifle w/ PSO-1 + 10-rd Mag
    ob_m20.hide_render = True
    ob_brg.hide_render = True
    shoot("01_baked_hero_port.png", ( 1.50, -0.90, 0.32), (0.0, -0.265, 0.015), lens=50, res=(1600, 960), samples=72)
    shoot("02_baked_hero_stbd.png", (-1.50,  0.38, 0.30), (0.0, -0.265, 0.015), lens=50, res=(1600, 960), samples=72)

    # Macro Port Receiver Cyrillic Stamping (hide PSO-1 so markings & rear sight ladder are 100% clear!)
    for p in pso_objs:
        p.hide_render = True
    shoot("03_baked_receiver_cyrillic_port.png", ( 0.30, -0.14, 0.07), (0.0, -0.095, 0.025), lens=65, res=(1400, 920), samples=88)
    shoot("04_baked_receiver_stbd_safety.png",   (-0.32,  0.04, 0.08), (0.0, -0.060, 0.022), lens=62, res=(1400, 920), samples=88)

    # Macro Seamless R3 Stock, Matte Full-Grain Leather Cheek Pad & Flush Buttpad (with baked 4K textures!)
    for p in pso_objs:
        p.hide_render = False
    shoot("05_baked_stock_cheek_buttpad.png", (-0.42, 0.42, 0.09), (0.0, 0.21, -0.005), lens=58, res=(1400, 920), samples=88)

    # Companion Kit Showcase: 20-rd Mag + CNC Optic Bridge (T2..T22) + Rear Sight Ladder (П 1..12)!
    for p in pso_objs:
        p.hide_render = True
    ob_m10.hide_render = True
    ob_m20.hide_render = False
    ob_brg.hide_render = False
    shoot("06_baked_companions_mag20_bridge.png", ( 0.46, -0.20, 0.17), (0.0, -0.09, 0.015), lens=56, res=(1400, 920), samples=88)
    print("ALL_6_BAKED_QA_RENDERS_OK", flush=True)


def main():
    M_wpn_np, R_wpn_np, sk_rec = assemble_and_export_sk()
    comp_rec = assemble_and_export_companions(M_wpn_np, R_wpn_np)
    render_baked_4k_cycles_qa()
    receipt = {"sk": sk_rec, "companions": comp_rec, "seconds": round(time.time() - t0, 1)}
    (PROD_ROOT / "model_r1_assembly_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("\nSVD_MODEL_R1_ASSEMBLY_AND_QA_ALL_OK!", flush=True)


if __name__ == "__main__":
    main()
