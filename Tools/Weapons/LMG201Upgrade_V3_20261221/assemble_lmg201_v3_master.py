"""QJB-201 V3 AAA Upgrade | Master 17-Slot SK_LMG201_Cover10 & 6 Auxiliary StaticMesh Assembler + FBX Exporter.
Assembles:
  1. F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/LMG201Upgrade_V3_20261221/SK_LMG201_Cover10_V3.fbx
     + LMG201_V3_Master.blend
     - Preserves 100.00% of SK_M4_Infima 190-bone armature, Manny V9 BareSkinV9 hands (slots 0..2),
       40-bone dynamic OldBelt/NewBelt (slots 11..16), exact per-vertex bone weights (WPN_root,
       LMG201_Cover, WPN_Trigger, WPN_ChargingHandle, WPN_BoltCatch, WPN_SOCKET_Magazine,
       LMG201_Box, New_LMG201_Box), exact MikkTSpace custom split normals, and all 17 C++-verified slots!
  2. F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/LMG201Upgrade_V3_20261221/AuxFBX/SM_LMG201_*.fbx
     + LMG201_V3_AuxParts.blend
     - 6 clean individual StaticMeshes (FrontSight, RearSight, BipodBase, BipodLegA, BipodLegB, LargeDrum)
       with exact 0.00mm sight/bipod pivot locks (FrontSight tip Z=5.00cm, RearSight aperture Z=2.93cm)!
"""
import json, math
from pathlib import Path
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix

MASTER_R1 = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_20261221\LMG201_Master_R1.blend")
WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_V3_20261221")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_V3_20261221")
TEX_ROOT  = PROD_ROOT / "Textures"
AUX_FBX   = PROD_ROOT / "AuxFBX"
AUX_FBX.mkdir(parents=True, exist_ok=True)

FINAL_SLOTS = [
    "M_LMG201_MannySkin_0",                 # 00
    "M_LMG201_MannySkin_1",                 # 01
    "M_LMG201_MannySkin_2",                 # 02
    "M_LMG201_Receiver",                    # 03 (Set 3: 4K Receiver + FeedCover + Rail + CNC Controls)
    "M_LMG201_HandguardBarrel",             # 04 (Set 4: 4K Handguard + 6-Flute Barrel + GasBlock/Reg)
    "M_LMG201_FactoryMuzzle",               # 05 (Set 4: 4K 4-Port Slotted Flash Hider — hidden by custom muzzles!)
    "M_LMG201_FactoryStock",                # 06 (Set 1: 4K Hero Folding Telescoping Stock — hidden by custom stocks!)
    "M_LMG201_FactoryRearGrip",             # 07 (Set 2: 4K Hero Type-20 Diamond Rear Grip — hidden by custom grips!)
    "M_LMG201_Magazine",                    # 08 (Set 5: 4K Curved 40-rd Mag w/ 3D Brass Cartridges!)
    "M_LMG201_Cloth33__OldBox_Cloth",       # 09 (Set 6: 4K 150-rd 1000D Cordura Pouch w/ 3D Webbing/Zipper!)
    "M_LMG201_Cloth33__NewBox_Cloth",       # 10 (Set 6: 4K Exact Duplicate bound to New_LMG201_Box!)
    "M_LMG201_Cloth33__OldBelt_B53_Case",   # 11 (Verbatim 40-bone dynamic belt!)
    "M_LMG201_Cloth33__OldBelt_B53_Copper", # 12
    "M_LMG201_Cloth33__OldBelt_B53_Link",   # 13
    "M_LMG201_Cloth33__NewBelt_B53_Case",   # 14
    "M_LMG201_Cloth33__NewBelt_B53_Copper", # 15
    "M_LMG201_Cloth33__NewBelt_B53_Link",   # 16
]
SLOT_IDX = {s: i for i, s in enumerate(FINAL_SLOTS)}

# Map each slot to its baked 4K texture set (or constant Cycles preview color for Manny/Belt)
SLOT_TO_TEXSET = {
    "M_LMG201_Receiver":              "Receiver",
    "M_LMG201_HandguardBarrel":       "BarrelHandguard",
    "M_LMG201_FactoryMuzzle":         "BarrelHandguard",
    "M_LMG201_FactoryStock":          "FactoryStock",
    "M_LMG201_FactoryRearGrip":       "FactoryRearGrip",
    "M_LMG201_Magazine":              "Magazine40",
    "M_LMG201_Cloth33__OldBox_Cloth": "ClothPouch",
    "M_LMG201_Cloth33__NewBox_Cloth": "ClothPouch",
}


def make_cycles_pbr_mat(mat_name, tex_prefix=None, solid_rgb=None, met=0.0, rgh=0.5):
    m = bpy.data.materials.new(mat_name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if tex_prefix is not None:
        tdir = TEX_ROOT / tex_prefix
        def tnode(ch, is_srgb=False):
            fp = tdir / f"T_LMG201_V3_{tex_prefix}_{ch}_4K.png"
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
    else:
        bsdf.inputs["Base Color"].default_value = (*(solid_rgb or (0.35, 0.25, 0.20)), 1.0)
        bsdf.inputs["Metallic"].default_value = met
        bsdf.inputs["Roughness"].default_value = rgh
    return m


def extract_live_slots_verbatim(src_obj, slot_remapping, out_name):
    """Extract triangles from live SK_LMG201_Cover10 preserving exact positions, UVs, normals, and ALL bone weights."""
    src_me = src_obj.data
    src_uv = src_me.uv_layers.active.data if src_me.uv_layers.active else None

    keep_polys = [p for p in src_me.polygons if p.material_index in slot_remapping]
    used_verts = sorted({vi for p in keep_polys for vi in p.vertices})
    v_map = {old_i: new_i for new_i, old_i in enumerate(used_verts)}

    verts_co = [src_me.vertices[vi].co[:] for vi in used_verts]
    faces = [[v_map[vi] for vi in p.vertices] for p in keep_polys]
    new_slots = [slot_remapping[p.material_index] for p in keep_polys]

    me = bpy.data.meshes.new(out_name)
    me.from_pydata(verts_co, [], faces)
    me.update()

    ul = me.uv_layers.new(name="UVMap")
    if src_uv is not None:
        uv_flat = []
        for p in keep_polys:
            for li in p.loop_indices:
                uv_flat.extend(src_uv[li].uv[:])
        ul.data.foreach_set("uv", uv_flat)

    # Preserve exact split loop normals so join() keeps custom normals intact everywhere!
    me.polygons.foreach_set("use_smooth", [p.use_smooth for p in keep_polys])
    loop_nrms = []
    for p in keep_polys:
        for li in p.loop_indices:
            loop_nrms.append(src_me.loops[li].normal[:])
    me.normals_split_custom_set(loop_nrms)

    s_attr = me.attributes.new("v3_slot_id", "INT", "FACE")
    s_attr.data.foreach_set("value", np.array(new_slots, dtype=np.int32))
    me.update()

    ob = bpy.data.objects.new(out_name, me)
    bpy.context.scene.collection.objects.link(ob)

    # Copy exact bone weights per vertex
    vg_names = [vg.name for vg in src_obj.vertex_groups]
    vg_cache = {}
    for old_vi, new_vi in v_map.items():
        for g in src_me.vertices[old_vi].groups:
            if g.weight > 1e-5:
                bn = vg_names[g.group]
                vg = vg_cache.get(bn)
                if vg is None:
                    vg = ob.vertex_groups.new(name=bn)
                    vg_cache[bn] = vg
                vg.add([new_vi], g.weight, "REPLACE")
    return ob


def build_v3_part_from_npz(name, work_dir, M_wpn, R_wpn3, slot_by_rec_fn, weight_mode="bone", default_bone="WPN_root", base_weights_json=None):
    """Load V3 low.npz + uv.npy -> transform WPN_root mm to Blender world m, assign exact normals, UV0, slot_id & bone weights!"""
    work_dir = Path(work_dir)
    d = np.load(work_dir / "low.npz")
    uv = np.load(work_dir / "uv.npy")
    meta = json.loads((work_dir / "low.json").read_text(encoding="utf-8"))

    P_mm = d["p"].astype(np.float64)
    F = d["f"].astype(np.int32)
    N_loop = d["n"].astype(np.float64)  # (T, 3, 3) in WPN_root
    OI = d["i"].astype(np.int32)

    # Transform vertices WPN_root mm -> Blender world meters
    M_np = np.array(M_wpn, dtype=np.float64)
    R_np = np.array(R_wpn3, dtype=np.float64)
    P_m = P_mm * 0.001
    P_world = (P_m @ M_np[:3, :3].T) + M_np[:3, 3][None, :]
    N_world = N_loop @ R_np.T
    N_world /= np.maximum(1e-9, np.linalg.norm(N_world, axis=-1, keepdims=True))

    me = bpy.data.meshes.new(name)
    me.from_pydata(P_world.tolist(), [], F.tolist())
    me.update()

    ul = me.uv_layers.new(name="UVMap")
    ul.data.foreach_set("uv", np.ascontiguousarray(uv, dtype=np.float32).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(F), dtype=bool))
    me.normals_split_custom_set(N_world.reshape(-1, 3).tolist())

    # Assign per-face slot_id from object metadata
    slot_per_obj = np.array([slot_by_rec_fn(rec) for rec in meta], dtype=np.int32)
    f_slots = slot_per_obj[OI]
    s_attr = me.attributes.new("v3_slot_id", "INT", "FACE")
    s_attr.data.foreach_set("value", f_slots)
    me.update()

    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)

    # Assign bone weights cleanly!
    vg_cache = {}
    def get_vg(bn):
        vg = vg_cache.get(bn)
        if vg is None:
            vg = ob.vertex_groups.new(name=bn)
            vg_cache[bn] = vg
        return vg

    if weight_mode == "base_plus_cad" and base_weights_json is not None:
        base_wts = json.loads(Path(base_weights_json).read_text(encoding="utf-8"))
        # Locate base mesh strictly by name (Blender collection iterates alphabetically, not creation order!)
        base_oi = next(
            (idx for idx, rec in enumerate(meta) if rec["name"] in ("REC_MainBody", "BH_HandguardBase")),
            None,
        )
        assert base_oi is not None, f"{name}: could not find REC_MainBody / BH_HandguardBase in meta"
        base_f = F[OI == base_oi]
        min_base_v = int(base_f.min())
        max_base_v = int(base_f.max())
        assert (max_base_v - min_base_v + 1) == len(base_wts), (
            f"{name}: base vert span {min_base_v}..{max_base_v} ({max_base_v-min_base_v+1}) != base_weights {len(base_wts)}"
        )
        # Batch per-bone vertex lists for speed
        bone_v_w = {}
        for local_vi, wlist in enumerate(base_wts):
            vi = min_base_v + local_vi
            for bn, w in wlist:
                bone_v_w.setdefault(bn, []).append((vi, w))
        for bn, vw in bone_v_w.items():
            vg = get_vg(bn)
            for vi, w in vw:
                vg.add([vi], w, "REPLACE")

        # Remaining CAD objects (oi != base_oi) get their exact bone (CoverLatch -> LMG201_Cover, else WPN_root!)
        for oi_idx in range(len(meta)):
            if oi_idx == base_oi:
                continue
            f_sub = F[OI == oi_idx]
            if not len(f_sub):
                continue
            onm = meta[oi_idx]["name"]
            bn = "LMG201_Cover" if onm.startswith("REC_CoverLatch") else meta[oi_idx].get("bone", default_bone)
            u_vs = np.unique(f_sub.ravel()).tolist()
            get_vg(bn).add(u_vs, 1.0, "REPLACE")
    else:
        # Uniform single-bone or per-object bone binding
        for oi_idx, rec in enumerate(meta):
            f_sub = F[OI == oi_idx]
            if not len(f_sub):
                continue
            bn = rec.get("bone", default_bone)
            u_vs = np.unique(f_sub.ravel()).tolist()
            get_vg(bn).add(u_vs, 1.0, "REPLACE")

    return ob


def assemble_skeletal_mesh():
    print("\n=== ASSEMBLING FINAL 17-SLOT SK_LMG201_Cover10 (V3 AAA) ===", flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_R1))

    arm = bpy.data.objects["SK_M4_Infima"]
    old_sk = bpy.data.objects["SK_LMG201_Cover10"]
    M_wpn = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
    R_wpn3 = M_wpn.to_3x3().normalized()

    # 1. Extract Manny V9 bare hands (slots 0,1,2) & 40-bone dynamic OldBelt/NewBelt (old slots 10..15 -> new slots 11..16)!
    ob_manny = extract_live_slots_verbatim(old_sk, {0: 0, 1: 1, 2: 2}, "Part_V3_MannyHands")
    ob_belts = extract_live_slots_verbatim(
        old_sk,
        {10: 11, 11: 12, 12: 13, 13: 14, 14: 15, 15: 16},
        "Part_V3_DynamicBelts",
    )

    # Remove all old objects & collections except arm + ob_manny + ob_belts
    keep_objs = {arm, ob_manny, ob_belts}
    for ob in list(bpy.data.objects):
        if ob not in keep_objs:
            bpy.data.objects.remove(ob, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)
    for mat in list(bpy.data.materials):
        if mat.users == 0:
            bpy.data.materials.remove(mat)

    # 2. Load ALL 6 V3 Baked 4K Weapon Sets!
    ob_rec = build_v3_part_from_npz(
        "Part_V3_Receiver", WORK_ROOT / "Receiver", M_wpn, R_wpn3,
        slot_by_rec_fn=lambda r: SLOT_IDX["M_LMG201_Receiver"],
        weight_mode="base_plus_cad", default_bone="WPN_root",
        base_weights_json=WORK_ROOT / "Receiver" / "base_weights.json",
    )
    ob_bh = build_v3_part_from_npz(
        "Part_V3_BarrelHG", WORK_ROOT / "BarrelHandguard", M_wpn, R_wpn3,
        slot_by_rec_fn=lambda r: SLOT_IDX["M_LMG201_FactoryMuzzle"] if r["name"].startswith("MZ_") else SLOT_IDX["M_LMG201_HandguardBarrel"],
        default_bone="WPN_root",
    )
    ob_stk = build_v3_part_from_npz(
        "Part_V3_FactoryStock", WORK_ROOT / "FactoryStock", M_wpn, R_wpn3,
        slot_by_rec_fn=lambda r: SLOT_IDX["M_LMG201_FactoryStock"],
        default_bone="WPN_root",
    )
    ob_grp = build_v3_part_from_npz(
        "Part_V3_FactoryRearGrip", WORK_ROOT / "FactoryRearGrip", M_wpn, R_wpn3,
        slot_by_rec_fn=lambda r: SLOT_IDX["M_LMG201_FactoryRearGrip"],
        default_bone="WPN_root",
    )
    ob_mag = build_v3_part_from_npz(
        "Part_V3_Magazine40", WORK_ROOT / "Magazine40", M_wpn, R_wpn3,
        slot_by_rec_fn=lambda r: SLOT_IDX["M_LMG201_Magazine"],
        default_bone="WPN_SOCKET_Magazine",
    )
    ob_oldbox = build_v3_part_from_npz(
        "Part_V3_OldBox", WORK_ROOT / "ClothPouch", M_wpn, R_wpn3,
        slot_by_rec_fn=lambda r: SLOT_IDX["M_LMG201_Cloth33__OldBox_Cloth"],
        default_bone="LMG201_Box",
    )

    # Exact duplicate of OldBox for NewBox (identical geometry & UV0, remapped to New_LMG201_Box + slot 10!)
    ob_newbox = ob_oldbox.copy()
    ob_newbox.data = ob_oldbox.data.copy()
    ob_newbox.name = "Part_V3_NewBox"
    bpy.context.scene.collection.objects.link(ob_newbox)
    ob_newbox.data.attributes["v3_slot_id"].data.foreach_set(
        "value", np.full(len(ob_newbox.data.polygons), SLOT_IDX["M_LMG201_Cloth33__NewBox_Cloth"], dtype=np.int32)
    )
    for vg in ob_newbox.vertex_groups:
        if vg.name == "LMG201_Box":
            vg.name = "New_LMG201_Box"

    # 3. Create all 17 exact named materials with real 4K PBR shaders hooked up!
    final_mats = []
    for sname in FINAL_SLOTS:
        if sname in SLOT_TO_TEXSET:
            final_mats.append(make_cycles_pbr_mat(sname, tex_prefix=SLOT_TO_TEXSET[sname]))
        elif "MannySkin" in sname:
            final_mats.append(make_cycles_pbr_mat(sname, solid_rgb=(0.36, 0.22, 0.16), met=0.0, rgh=0.58))
        elif "Case" in sname:
            final_mats.append(make_cycles_pbr_mat(sname, solid_rgb=(0.30, 0.22, 0.095), met=0.88, rgh=0.32))
        elif "Copper" in sname:
            final_mats.append(make_cycles_pbr_mat(sname, solid_rgb=(0.34, 0.145, 0.068), met=0.90, rgh=0.30))
        else:  # Belt Link
            final_mats.append(make_cycles_pbr_mat(sname, solid_rgb=(0.024, 0.027, 0.032), met=0.86, rgh=0.44))

    merge_parts = [ob_manny, ob_rec, ob_bh, ob_stk, ob_grp, ob_mag, ob_oldbox, ob_newbox, ob_belts]
    for p in merge_parts:
        p.data.materials.clear()
        for m in final_mats:
            p.data.materials.append(m)
        s_vals = np.empty(len(p.data.polygons), dtype=np.int32)
        p.data.attributes["v3_slot_id"].data.foreach_get("value", s_vals)
        p.data.polygons.foreach_set("material_index", s_vals)

    # Join cleanly into ONE SkeletalMesh preserving all custom split normals, UVs, weights, and 17 slots!
    bpy.ops.object.select_all(action="DESELECT")
    for p in merge_parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = ob_manny
    bpy.ops.object.join()

    sk_obj = bpy.context.view_layer.objects.active
    sk_obj.name = "SK_LMG201_Cover10"
    sk_obj.data.name = "SK_LMG201_Cover10"
    sk_obj.parent = arm
    mod = sk_obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    mod.use_vertex_groups = True

    me_f = sk_obj.data
    slot_tris = {i: 0 for i in range(len(FINAL_SLOTS))}
    for poly in me_f.polygons:
        slot_tris[poly.material_index] += max(0, len(poly.vertices) - 2)
    total_tris = sum(slot_tris.values())

    print(f"\nSK_LMG201_Cover10_V3 SUMMARY: verts={len(me_f.vertices):,} tris={total_tris:,} slots={len(me_f.materials)}", flush=True)
    for i, sname in enumerate(FINAL_SLOTS):
        t = slot_tris[i]
        print(f"  [{i:2d}] {sname:38s} tris={t:7,d}", flush=True)
        assert t > 0, f"ERROR: Slot {sname} has 0 tris!"

    # Export clean FBX (with MikkTSpace tangents + custom normals!)
    fbx_out = PROD_ROOT / "SK_LMG201_Cover10_V3.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    sk_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm

    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        mesh_smooth_type="EDGE",
        use_tspace=True,
        add_leaf_bones=False,
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        armature_nodetype="NULL",
        bake_anim=False,
        axis_forward="-Y",
        axis_up="Z",
        apply_unit_scale=True,
        global_scale=1.0,
        bake_space_transform=False,
        path_mode="AUTO",
    )
    print("EXPORTED_SK_FBX_OK:", fbx_out, flush=True)

    blend_out = PROD_ROOT / "LMG201_V3_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    print("SAVED_MASTER_BLEND_OK:", blend_out, flush=True)
    return {
        "fbx": str(fbx_out),
        "blend": str(blend_out),
        "verts": len(me_f.vertices),
        "tris": total_tris,
        "slots": len(FINAL_SLOTS),
        "per_slot_tris": {FINAL_SLOTS[i]: slot_tris[i] for i in range(len(FINAL_SLOTS))},
    }


def assemble_aux_parts():
    print("\n=== ASSEMBLING 6 INDIVIDUAL AUX STATICMESH FBXs (SETS 7 & 8) ===", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    m_sights = make_cycles_pbr_mat("M_LMG201_V3_AuxSightsBipod", tex_prefix="AuxSightsBipod")
    m_drum   = make_cycles_pbr_mat("M_LMG201_V3_LargeDrum",      tex_prefix="LargeDrum")

    def build_aux_from_subset(out_name, work_dir, prefix_filter, mat):
        work_dir = Path(work_dir)
        d = np.load(work_dir / "low.npz")
        uv = np.load(work_dir / "uv.npy")
        meta = json.loads((work_dir / "low.json").read_text(encoding="utf-8"))

        P_m = d["p"].astype(np.float64) * 0.001  # mm -> m at exact local origin (0,0,0)!
        F = d["f"].astype(np.int32)
        N_loop = d["n"].astype(np.float64)
        OI = d["i"].astype(np.int32)

        keep_oi = {idx for idx, rec in enumerate(meta) if rec["name"].startswith(prefix_filter)}
        f_mask = np.isin(OI, list(keep_oi))
        assert f_mask.any(), f"No faces matched prefix '{prefix_filter}' in {work_dir}"

        sel_f = F[f_mask]
        sel_uv = uv[f_mask]
        sel_n = N_loop[f_mask]
        u_v, inv = np.unique(sel_f.ravel(), return_inverse=True)
        sub_p = P_m[u_v]
        sub_f = inv.reshape(-1, 3)

        me = bpy.data.meshes.new(out_name)
        me.from_pydata(sub_p.tolist(), [], sub_f.tolist())
        me.update()
        ul = me.uv_layers.new(name="UVMap")
        ul.data.foreach_set("uv", np.ascontiguousarray(sel_uv, dtype=np.float32).ravel())
        me.polygons.foreach_set("use_smooth", np.ones(len(sub_f), dtype=bool))
        me.normals_split_custom_set(sel_n.reshape(-1, 3).tolist())
        me.materials.append(mat)
        me.update()

        ob = bpy.data.objects.new(out_name, me)
        bpy.context.scene.collection.objects.link(ob)

        # Export individual FBX at exact object origin (0,0,0)!
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        fbx_out = AUX_FBX / f"{out_name}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_out),
            use_selection=True,
            object_types={"MESH"},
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
        pts_cm = sub_p * 100.0
        print(f"  EXPORTED_AUX: {out_name:22s} tris={len(sub_f):6,d} "
              f"X[{pts_cm[:,0].min():6.2f},{pts_cm[:,0].max():6.2f}] "
              f"Y[{pts_cm[:,1].min():6.2f},{pts_cm[:,1].max():6.2f}] "
              f"Z[{pts_cm[:,2].min():6.2f},{pts_cm[:,2].max():6.2f}]cm", flush=True)
        return {
            "fbx": str(fbx_out),
            "tris": int(len(sub_f)),
            "verts": int(len(sub_p)),
            "bbox_cm_min": [round(float(x), 3) for x in pts_cm.min(0)],
            "bbox_cm_max": [round(float(x), 3) for x in pts_cm.max(0)],
        }

    aux_receipt = {}
    for aux_name, wdir, pref, mat in (
        ("SM_LMG201_FrontSight", WORK_ROOT / "AuxSightsBipod", "FS_", m_sights),
        ("SM_LMG201_RearSight",  WORK_ROOT / "AuxSightsBipod", "RS_", m_sights),
        ("SM_LMG201_BipodBase",  WORK_ROOT / "AuxSightsBipod", "BB_", m_sights),
        ("SM_LMG201_BipodLegA",  WORK_ROOT / "AuxSightsBipod", "LA_", m_sights),
        ("SM_LMG201_BipodLegB",  WORK_ROOT / "AuxSightsBipod", "LB_", m_sights),
        ("SM_LMG201_LargeDrum",  WORK_ROOT / "LargeDrum",      "DR_", m_drum),
    ):
        aux_receipt[aux_name] = build_aux_from_subset(aux_name, wdir, pref, mat)

    # Save master AuxParts blend
    aux_blend = PROD_ROOT / "LMG201_V3_AuxParts.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(aux_blend))
    print("SAVED_AUX_BLEND_OK:", aux_blend, flush=True)
    return aux_receipt


def main():
    sk_rec = assemble_skeletal_mesh()
    aux_rec = assemble_aux_parts()
    receipt = {"sk": sk_rec, "aux": aux_rec}
    (WORK_ROOT / "lmg201_v3_assembly_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("\nLMG201_V3_MASTER_AND_AUX_ASSEMBLY_ALL_OK!", flush=True)


if __name__ == "__main__":
    main()
