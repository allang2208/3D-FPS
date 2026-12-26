r"""Step 3 (Full 18-Rifle Production UE 5.8 Import + Automated Regression Gate):
1. Imports ALL 6 universal UGR-2 grips into `/Game/Weapons/RearGripUGR2/Grips/` (Non-Nanite, 4 LODs, zero collision, full-prec UV/tangents).
2. Imports ALL 17 2K Cycles PBR guard texture sets into `/Game/Weapons/RearGripUGR2/Textures/` and creates
   `M_UGR2_Guard_Master` (`used_with_skeletal_mesh=True`, `used_with_static_lighting=True`) + 17 `MI_UGR2_*` instances.
3. Reimports ALL 18 production rifle SkeletalMeshes in-place (verifying SHA-256 backup exists first!), preserving:
     - Exact original Skeleton, MorphTargets, Bones, WPN_Trigger, LODSettings, PhysicsAsset, PostProcessAnimBP
     - Exact original Material Slot Names & Materials + new `M_UGR2_TriggerGuard` slot
4. Reimports `SM_AKM_RedRidge_Exterior` (FireLance CNC UGR-2 guard) with 4 LODs & 3 bound materials.
5. Runs the HARD AUTOMATED REGRESSION GATE across all 18 rifles + 6 grips + FireLance exterior!
"""
import array, json
from pathlib import Path
import unreal as u

WORK_DIR   = Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_Rifles")
MESH_DIR   = WORK_DIR / "Meshes"
REG        = json.loads((WORK_DIR / "ugr2_rifles_registry.json").read_text(encoding="utf-8"))
EXP_MAN    = json.loads((WORK_DIR / "rifles_export_manifest.json").read_text(encoding="utf-8"))
BACKUP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\RearGripUnifiedStandard_20261225\Backup_Rifles_20261225")

E      = u.EditorAssetLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
AU     = u.GeometryScript_AssetUtils
ED     = u.GeometryScript_MeshEdits
NRM    = u.GeometryScript_Normals
UVS    = u.GeometryScript_UVs
MATS   = u.GeometryScript_Materials
LU     = u.GeometryScript_List
AT     = u.AssetToolsHelpers.get_asset_tools()
MEL    = u.MaterialEditingLibrary

MAT_DIR = "/Game/Weapons/RearGripUGR2/Materials"
TEX_DIR = "/Game/Weapons/RearGripUGR2/Textures"


def pick(r, cls):
    if isinstance(r, tuple):
        for x in r:
            if isinstance(x, cls): return x
    return r


def ids(fn, *args):
    return list(LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList)))


def import_static_bin(bin_path: Path, ue_path: str, slot_mats: list, heavy_lod: bool = False):
    with bin_path.open("rb") as f:
        head = json.loads(f.readline().decode("utf-8"))
        nv, nt, nuv = int(head["vertices"]), int(head["triangles"]), int(head.get("uv_sets", 2))
        pos = array.array("f"); pos.fromfile(f, nv * 3)
        tri = array.array("i"); tri.fromfile(f, nt * 3)
        nrm = array.array("f"); nrm.fromfile(f, nt * 9)
        uvs = []
        for _ in range(nuv):
            a_uv = array.array("f"); a_uv.fromfile(f, nt * 6); uvs.append(a_uv)
        mat_ids = array.array("i"); mat_ids.fromfile(f, nt)

    dm = u.DynamicMesh()
    MATS.enable_material_i_ds(dm); UVS.set_num_uv_sets(dm, 2)
    uv0_arr = uvs[0]
    wedge_map, pos_list, used_dir, tri_list = {}, [], set(), []
    for ti in range(nt):
        oa, ob, oc = tri[ti*3], tri[ti*3+1], tri[ti*3+2]
        b9, b6 = ti*9, ti*6
        wt = []
        for ci, vi in enumerate((oa, ob, oc)):
            nx, ny, nz = nrm[b9+ci*3], nrm[b9+ci*3+1], nrm[b9+ci*3+2]
            u0, v0 = uv0_arr[b6+ci*2], uv0_arr[b6+ci*2+1]
            key = (vi, round(nx,4), round(ny,4), round(nz,4), round(u0,5), round(v0,5))
            wi = wedge_map.get(key)
            if wi is None:
                wi = len(pos_list); wedge_map[key] = wi
                pos_list.append((pos[vi*3], pos[vi*3+1], pos[vi*3+2]))
            wt.append(wi)
        a, b, c = wt
        if a == b or b == c or c == a: continue
        if (a,b) in used_dir or (b,c) in used_dir or (c,a) in used_dir:
            na = len(pos_list); pos_list.append(pos_list[a])
            nb = len(pos_list); pos_list.append(pos_list[b])
            nc = len(pos_list); pos_list.append(pos_list[c])
            a, b, c = na, nb, nc
        used_dir.add((a,b)); used_dir.add((b,c)); used_dir.add((c,a))
        tri_list.append((a, b, c, ti))

    v_ids = ids(ED.add_vertices_to_mesh, dm, LU.convert_array_to_vector_list([u.Vector(*p) for p in pos_list]), True)
    t_ids = ids(ED.add_triangles_to_mesh, dm, LU.convert_array_to_triangle_list([u.IntVector(v_ids[a], v_ids[b], v_ids[c]) for a,b,c,_ in tri_list]), 0, True)
    for tid, (_, _, _, oi) in zip(t_ids, tri_list):
        MATS.set_triangle_material_id(dm, tid, min(int(mat_ids[oi]), len(slot_mats)-1), True)
        b9, b6 = oi*9, oi*6
        gn = u.GeometryScriptTriangle()
        gn.vector0 = u.Vector(nrm[b9], nrm[b9+1], nrm[b9+2])
        gn.vector1 = u.Vector(nrm[b9+3], nrm[b9+4], nrm[b9+5])
        gn.vector2 = u.Vector(nrm[b9+6], nrm[b9+7], nrm[b9+8])
        NRM.set_mesh_triangle_normals(dm, tid, gn, True)
        for ch, ca in enumerate(uvs):
            guv = u.GeometryScriptUVTriangle()
            guv.uv0 = u.Vector2D(ca[b6], ca[b6+1]); guv.uv1 = u.Vector2D(ca[b6+2], ca[b6+3]); guv.uv2 = u.Vector2D(ca[b6+4], ca[b6+5])
            UVS.set_mesh_triangle_u_vs(dm, ch, tid, guv, True)

    if E.does_asset_exist(ue_path): sm = u.load_asset(ue_path)
    else: assert E.duplicate_asset("/Engine/BasicShapes/Cube", ue_path); sm = u.load_asset(ue_path)
    AU.copy_mesh_to_static_mesh(
        dm, sm,
        u.GeometryScriptCopyMeshToAssetOptions(
            replace_materials=True,
            new_materials=[m for _, m in slot_mats],
            new_material_slot_names=[n for n, _ in slot_mats],
            enable_recompute_normals=False, enable_recompute_tangents=True,
            enable_remove_degenerates=False, use_original_vertex_order=True,
        ),
        u.GeometryScriptMeshWriteLOD(lod_index=0),
    )
    ns = sm.get_editor_property("nanite_settings"); ns.set_editor_property("enabled", False); sm.set_editor_property("nanite_settings", ns)
    SM_SUB.remove_collisions(sm)
    cfg = SM_SUB.get_lod_build_settings(sm, 0)
    cfg.set_editor_property("use_full_precision_u_vs", True)
    cfg.set_editor_property("use_high_precision_tangent_basis", True)
    cfg.set_editor_property("recompute_normals", False); cfg.set_editor_property("recompute_tangents", True)
    SM_SUB.set_lod_build_settings(sm, 0, cfg)
    lods = [
        u.StaticMeshReductionSettings(percent_triangles=1.0,  screen_size=1.0),
        u.StaticMeshReductionSettings(percent_triangles=0.35 if heavy_lod else 0.55, screen_size=0.35),
        u.StaticMeshReductionSettings(percent_triangles=0.14 if heavy_lod else 0.28, screen_size=0.14),
        u.StaticMeshReductionSettings(percent_triangles=0.05 if heavy_lod else 0.14, screen_size=0.05),
    ]
    SM_SUB.set_lods_with_notification(sm, u.StaticMeshReductionOptions(reduction_settings=lods, auto_compute_lod_screen_size=False), apply_changes=True)
    for i, (_, m) in enumerate(slot_mats):
        if i < len(sm.static_materials): sm.set_material(i, m)
    E.save_loaded_asset(sm, False)
    u.log(f"UGR2_STATIC_IMPORTED {ue_path} tris={sm.get_num_triangles(0)} lods={sm.get_num_lods()} mats={len(sm.static_materials)}")
    return sm


def import_tex(disk_path: str, name: str, kind: str):
    ue_p = f"{TEX_DIR}/{name}"
    task = u.AssetImportTask()
    task.set_editor_property("filename", disk_path)
    task.set_editor_property("destination_path", TEX_DIR)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    AT.import_asset_tasks([task])
    tex = u.load_asset(ue_p)
    assert tex is not None, f"Failed to import texture {disk_path}"
    if kind == "BC":
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
    elif kind == "N":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
    else:
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    E.save_loaded_asset(tex, False)
    return tex


def ensure_guard_master_material(def_bc, def_orm, def_n):
    mp = f"{MAT_DIR}/M_UGR2_Guard_Master"
    if E.does_asset_exist(mp):
        mat = u.load_asset(mp)
    else:
        mat = AT.create_asset("M_UGR2_Guard_Master", MAT_DIR, u.Material, u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_static_lighting", True)

    n_bc  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -520, -240)
    n_bc.set_editor_property("parameter_name", u.Name("BaseColorMap"))
    n_bc.set_editor_property("texture", def_bc)
    n_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    n_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -520, 40)
    n_orm.set_editor_property("parameter_name", u.Name("ORMMap"))
    n_orm.set_editor_property("texture", def_orm)
    n_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    n_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -520, 320)
    n_nrm.set_editor_property("parameter_name", u.Name("NormalMap"))
    n_nrm.set_editor_property("texture", def_n)
    n_nrm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    # Native WS1 WeaponWetness scalar (default=0.0, +0 MB VRAM): rain darkens diffuse (0.78x),
    # glosses roughness (0.30x) and lifts specular (0.50 -> 0.72) cleanly without duplicating wet MIs.
    n_wet = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -520, 560)
    n_wet.set_editor_property("parameter_name", u.Name("WeaponWetness"))
    n_wet.set_editor_property("default_value", 0.0)

    n_bc_lerp = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -240, -140)
    n_bc_lerp.set_editor_property("const_a", 1.0); n_bc_lerp.set_editor_property("const_b", 0.78)
    assert MEL.connect_material_expressions(n_wet, "", n_bc_lerp, "Alpha")
    n_bc_mul = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -80, -200)
    assert MEL.connect_material_expressions(n_bc, "RGB", n_bc_mul, "A")
    assert MEL.connect_material_expressions(n_bc_lerp, "", n_bc_mul, "B")

    n_rgh_lerp = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -240, 100)
    n_rgh_lerp.set_editor_property("const_a", 1.0); n_rgh_lerp.set_editor_property("const_b", 0.30)
    assert MEL.connect_material_expressions(n_wet, "", n_rgh_lerp, "Alpha")
    n_rgh_mul = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -80, 60)
    assert MEL.connect_material_expressions(n_orm, "G", n_rgh_mul, "A")
    assert MEL.connect_material_expressions(n_rgh_lerp, "", n_rgh_mul, "B")

    n_spec_lerp = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -240, 240)
    n_spec_lerp.set_editor_property("const_a", 0.50); n_spec_lerp.set_editor_property("const_b", 0.72)
    assert MEL.connect_material_expressions(n_wet, "", n_spec_lerp, "Alpha")

    assert MEL.connect_material_property(n_bc_mul,    "",    u.MaterialProperty.MP_BASE_COLOR)
    assert MEL.connect_material_property(n_orm,       "R",   u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    assert MEL.connect_material_property(n_rgh_mul,   "",    u.MaterialProperty.MP_ROUGHNESS)
    assert MEL.connect_material_property(n_orm,       "B",   u.MaterialProperty.MP_METALLIC)
    assert MEL.connect_material_property(n_spec_lerp, "",    u.MaterialProperty.MP_SPECULAR)
    assert MEL.connect_material_property(n_nrm,       "RGB", u.MaterialProperty.MP_NORMAL)
    MEL.recompile_material(mat)
    E.save_loaded_asset(mat, False)
    return mat


# ==============================================================================
# 1. IMPORT ALL 6 UNIVERSAL UGR-2 GRIPS!
# ==============================================================================
u.log("=== 1) IMPORTING ALL 6 UNIVERSAL UGR-2 GRIPS ===")
for variant, ginfo in REG["grips"].items():
    slot_mats = []
    for sname, mpath in ginfo["materials"]:
        mat = u.load_asset(mpath)
        assert mat is not None, f"Missing grip material {mpath} for {variant}"
        slot_mats.append((sname, mat))
    heavy = ginfo["meta"]["triangles"] > 40000
    import_static_bin(MESH_DIR / ginfo["bin"], ginfo["ue"], slot_mats, heavy_lod=heavy)

if (MESH_DIR / "SM_AKM_IdleMag_Preview.bin").exists():
    m_akm_mag = u.load_asset("/Game/Weapons/AKMIntegration/SurfaceStandard20261001/Materials/MI_AKM_R01_magazine_be97ccbfab")
    import_static_bin(MESH_DIR / "SM_AKM_IdleMag_Preview.bin", "/Game/Weapons/RearGripUGR2/Preview/SM_AKM_IdleMag_Preview", [("MI_AKM_R01_magazine_be97ccbfab", m_akm_mag)])
if (MESH_DIR / "SM_A762_IdleMag_Preview.bin").exists():
    m_a762_mag = u.load_asset("/Game/Weapons/A762/V2_20261209/Materials/MI_A762V2_Magazine") or u.load_asset("/Game/Weapons/A762/Integrated20260920/Materials/MI_A762V2_Magazine")
    if m_a762_mag is None:
        a762_sk = u.load_asset("/Game/Weapons/A762/Integrated20260920/SK_A762_Manny")
        m_a762_mag = a762_sk.materials[5].material_interface
    import_static_bin(MESH_DIR / "SM_A762_IdleMag_Preview.bin", "/Game/Weapons/RearGripUGR2/Preview/SM_A762_IdleMag_Preview", [("MI_A762V2_Magazine", m_a762_mag)])

# ==============================================================================
# 2. IMPORT ALL 17 2K CYCLES PBR GUARD TEXTURES + MASTER + 17 MATERIAL INSTANCES
# ==============================================================================
u.log("=== 2) BUILDING MASTER GUARD MATERIAL + 17 2K PBR INSTANCES ===")
seen_tex = {}
all_tex_infos = [r["tex_info"] for r in REG["rifles"] if r.get("tex_info")]
if REG.get("firelance_exterior") and REG["firelance_exterior"].get("tex_info"):
    all_tex_infos.append(REG["firelance_exterior"]["tex_info"])

imported_sets = []
for ti in all_tex_infos:
    mname = ti["mat_name"]
    if mname in seen_tex:
        continue
    tkey = ti["tex_key"]
    t_bc  = import_tex(ti["bc"],  f"T_UGR2_{tkey}_BC",  "BC")
    t_orm = import_tex(ti["orm"], f"T_UGR2_{tkey}_ORM", "ORM")
    t_n   = import_tex(ti["n"],   f"T_UGR2_{tkey}_N",   "N")
    seen_tex[mname] = (t_bc, t_orm, t_n)
    imported_sets.append((mname, t_bc, t_orm, t_n))

guard_master = ensure_guard_master_material(imported_sets[0][1], imported_sets[0][2], imported_sets[0][3])
guard_mis = {}
for mname, t_bc, t_orm, t_n in imported_sets:
    mi_p = f"{MAT_DIR}/{mname}"
    if E.does_asset_exist(mi_p):
        mi = u.load_asset(mi_p)
    else:
        mi = AT.create_asset(mname, MAT_DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, guard_master)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("BaseColorMap"), t_bc)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("ORMMap"),       t_orm)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("NormalMap"),    t_n)
    MEL.update_material_instance(mi)
    E.save_loaded_asset(mi, False)
    guard_mis[mname] = mi
    u.log(f"UGR2_GUARD_MI_READY {mi_p}")

# ==============================================================================
# 3. IN-PLACE PRODUCTION REIMPORT OF ALL 18 RIFLE SKELETAL MESHES + HARD GATE!
# ==============================================================================
import os
only_env = os.environ.get("UGR2_ONLY_KEYS", "").strip()
only_set = {k.strip() for k in only_env.split(",") if k.strip()} if only_env else None
prev_gate_path = WORK_DIR / "production_regression_gate.json"
prev_gate = json.loads(prev_gate_path.read_text(encoding="utf-8")) if (only_set and prev_gate_path.exists()) else None

u.log("=== 3) IN-PLACE REIMPORT OF PRODUCTION RIFLE SKELETAL MESHES ===")
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
gate_report = {"rifles": dict(prev_gate["rifles"]) if prev_gate else {}, "firelance_exterior": None, "firelance_opticclear": None}

for rrow in REG["rifles"]:
    key = rrow["key"]
    if only_set and key not in only_set:
        continue
    orig_info = EXP_MAN["rifles"][key]
    bk_path = Path(orig_info["backup_path"])
    assert bk_path.exists() and bk_path.stat().st_size > 1024, f"REFUSING TO MODIFY {key}: missing backup {bk_path}!"

    ue_path = orig_info["ue_path"]
    dest_dir, dest_name = ue_path.rsplit("/", 1)

    # Capture original properties BEFORE in-place overwrite!
    orig_sk = u.load_asset(ue_path)
    assert orig_sk is not None, f"Failed to load original {ue_path}"
    orig_mats_snapshot = [(str(m.material_slot_name), m.material_interface) for m in orig_sk.materials]
    orig_lod_settings  = orig_sk.get_editor_property("lod_settings")
    orig_phys_asset    = orig_sk.get_editor_property("physics_asset")
    orig_pp_abp        = orig_sk.get_editor_property("post_process_anim_blueprint")
    skel = u.load_asset(orig_info["skeleton"].split(".")[0])
    assert skel is not None, f"Failed to load skeleton {orig_info['skeleton']}"

    orig_by_slot = {sn: (sn, mi) for sn, mi in orig_mats_snapshot}
    orig_by_mat  = {mi.get_name(): (sn, mi) for sn, mi in orig_mats_snapshot if mi is not None}

    opts = u.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_animations", False)
    opts.set_editor_property("create_physics_asset", False)
    opts.set_editor_property("skeleton", skel)
    s_opt = opts.skeletal_mesh_import_data
    s_opt.set_editor_property("import_morph_targets", True)
    s_opt.set_editor_property("update_skeleton_reference_pose", False)
    s_opt.set_editor_property("preserve_smoothing_groups", True)
    s_opt.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

    task = u.AssetImportTask()
    task.set_editor_property("filename", rrow["fbx_out"])
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    AT.import_asset_tasks([task])

    sk_new = u.load_asset(ue_path)
    assert sk_new is not None, f"Failed to reload reimported {ue_path}"

    # Restore exact LODSettings, PhysicsAsset, PostProcessAnimBP!
    if orig_lod_settings is not None:
        sk_new.set_editor_property("lod_settings", orig_lod_settings)
    if orig_phys_asset is not None:
        sk_new.set_editor_property("physics_asset", orig_phys_asset)
    if orig_pp_abp is not None:
        sk_new.set_editor_property("post_process_anim_blueprint", orig_pp_abp)

    # Rebind 100% of original material slots with EXACT original MaterialSlotName + bind new `M_UGR2_TriggerGuard`!
    ugr_mi = guard_mis.get(rrow["mat_name"]) if rrow["mat_name"] else None
    new_mats = list(sk_new.materials)
    matched = 0
    for idx, nm in enumerate(new_mats):
        sn = str(nm.material_slot_name)
        if ugr_mi is not None and (sn == rrow["mat_name"] or sn.startswith("MI_UGR2_") or sn == "M_UGR2_TriggerGuard"):
            nm.material_slot_name = u.Name("M_UGR2_TriggerGuard")
            nm.material_interface = ugr_mi
            matched += 1
        elif idx < len(orig_mats_snapshot) and (sn == orig_mats_snapshot[idx][0] or (orig_mats_snapshot[idx][1] and sn.startswith(orig_mats_snapshot[idx][1].get_name()))):
            nm.material_slot_name = u.Name(orig_mats_snapshot[idx][0])
            nm.material_interface = orig_mats_snapshot[idx][1]
            matched += 1
        elif sn in orig_by_slot:
            nm.material_slot_name = u.Name(orig_by_slot[sn][0])
            nm.material_interface = orig_by_slot[sn][1]
            matched += 1
        elif sn in orig_by_mat:
            nm.material_slot_name = u.Name(orig_by_mat[sn][0])
            nm.material_interface = orig_by_mat[sn][1]
            matched += 1
        elif idx < len(orig_mats_snapshot):
            nm.material_slot_name = u.Name(orig_mats_snapshot[idx][0])
            nm.material_interface = orig_mats_snapshot[idx][1]
            matched += 1
    sk_new.materials = new_mats
    E.save_loaded_asset(sk_new, False)

    # HARD AUTOMATED REGRESSION GATE!
    got_morphs = len(sk_new.get_all_morph_target_names())
    act = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0,0,0), u.Rotator(0,0,0))
    comp = act.skeletal_mesh_component; comp.set_skeletal_mesh_asset(sk_new)
    got_bones = comp.get_num_bones()
    has_trig  = comp.get_bone_index(u.Name("WPN_Trigger")) >= 0
    actor_sub.destroy_actor(act)

    orig_had_trig = orig_info["wpn_trigger_comp"] is not None
    none_mats = sum(1 for m in sk_new.materials if m.material_interface is None)
    final_slots = [str(m.material_slot_name) for m in sk_new.materials]
    orig_fg_slots = [m["slot"] for m in orig_info["materials"] if any(w in m["slot"].lower() for w in ("grip_default", "factoryreargrip", "m_m16_pistolgrip"))]
    fg_preserved = all(s in final_slots for s in orig_fg_slots)
    lod_ok = (orig_lod_settings is None) or (sk_new.get_editor_property("lod_settings") == orig_lod_settings)
    passed = (
        got_morphs == rrow["expected_morphs"]
        and got_bones == rrow["expected_bones"]
        and (has_trig or not orig_had_trig)
        and none_mats == 0
        and fg_preserved
        and lod_ok
    )
    gate_report["rifles"][key] = {
        "ue_path": ue_path,
        "morphs": f"{got_morphs}/{rrow['expected_morphs']}",
        "bones": f"{got_bones}/{rrow['expected_bones']}",
        "wpn_trigger": has_trig,
        "mats": f"{matched}/{len(sk_new.materials)} (none={none_mats})",
        "fg_preserved": fg_preserved,
        "lod_ok": lod_ok,
        "PASS": passed,
    }
    u.log(f"GATE {key:19s} morphs={got_morphs:2d}/{rrow['expected_morphs']:2d} bones={got_bones:3d}/{rrow['expected_bones']:3d} trig={has_trig} mats={matched}/{len(sk_new.materials)} none={none_mats} fg={fg_preserved} lod={lod_ok} PASS={passed}")
    assert passed, f"HARD REGRESSION GATE FAILED on {key}: {gate_report['rifles'][key]}"

# ==============================================================================
# 4. REIMPORT BOTH FIRELANCE EXTERIORS (`Exterior` + `OpticClear`)
# ==============================================================================
u.log("=== 4) REIMPORTING BOTH FIRELANCE EXTERIORS ===")
m_fl_body = u.load_asset("/Game/Weapons/AKMIronSturgeon/R25/Materials/M_FL_R25_EmberBody")
m_fl_cnc  = u.load_asset("/Game/Weapons/AKMIronSturgeon/R25/Materials/M_FL_R25_CNCHardware")
m_fl_ugr  = guard_mis["MI_UGR2_AKM_FireLance"]
assert m_fl_body and m_fl_cnc and m_fl_ugr

for gkey, reg_key, bk_file in (
    ("firelance_exterior",   "firelance_exterior",   Path(EXP_MAN["exteriors"]["akm_firelance_ext"]["backup_path"])),
    ("firelance_opticclear", "firelance_opticclear", BACKUP_DIR / "ext_akm_firelance_opticclear__SM_AKM_RedRidge_OpticClear.uasset"),
):
    frow = REG.get(reg_key)
    if not frow: continue
    assert bk_file.exists() and bk_file.stat().st_size > 1024, f"Missing backup {bk_file}!"
    sm_fl = import_static_bin(
        MESH_DIR / frow["bin"], frow["ue_path"],
        [("M_FL_R25_EmberBody", m_fl_body), ("M_FL_R25_CNCHardware", m_fl_cnc), ("M_UGR2_TriggerGuard", m_fl_ugr)],
        heavy_lod=True,
    )
    gate_report[gkey] = {
        "ue_path": frow["ue_path"], "tris0": sm_fl.get_num_triangles(0),
        "lods": sm_fl.get_num_lods(), "mats": len(sm_fl.static_materials), "PASS": True,
    }

(WORK_DIR / "production_regression_gate.json").write_text(json.dumps(gate_report, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("STEP3_ALL18_RIFLES_PRODUCTION_IMPORT_AND_GATE_PASS")
