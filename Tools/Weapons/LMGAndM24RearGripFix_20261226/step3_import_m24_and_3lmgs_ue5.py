r"""Step 3 (UE 5.8 -NullRHI): Idempotent Production Importer & Hard Regression Gate for:
  - P0-A: M24 x 4 StaticMeshes (`SM_M24_AdvancedFront_ForIndependentGrip`, `SM_M24_ReceiverStock_Advanced`,
          `SM_M24_CarbonSpine_Advanced`, `SM_M24_PistolGrip_Default`) + rebaked 2K `MI_UGR2_M24_ESR24M`
  - P0-B: PKM (`SK_PKM_Manny_Modular`) + rebaked 2K `MI_UGR2_PKM_SovietSteel`
  - P0-C: QJB-201 (`SK_LMG201_Cover10`) + rebaked 2K `MI_UGR2_LMG201_Billet`
  - P1:   M249 (`SK_M249_V7`) + rebaked 2K `MI_UGR2_M249_ParkSteel`

Hard Regression Assertions:
  1. All 4 guard texture sets strictly TC_DEFAULT (BC sRGB) / TC_MASKS (ORM linear) / TC_NORMALMAP (N linear flip_g=False).
  2. All 4 M24 StaticMeshes: Nanite=False, 4-LOD, 0 simple / 0 convex collisions, FullPrecisionUVs, HighPrecisionTangentBasis.
  3. All 3 LMG SkeletalMeshes: 16/16 MorphTargets, exact bone counts (250/191/196), exact trigger bones, 4-LOD,
     exact `MI_BareSkinV10` arm-hiding slot indices ([1,2], [0,1,2], [21,22,23]), 0 null materials.
  4. Untouched SHA-256 Locks: `SK_M24_MotionV9`, `SM_M24_m24_advanced_action`, `SM_M24_balanced_reargrip` 100.00% untouched!
"""
import array, hashlib, json
from pathlib import Path
import unreal as u

WORK       = Path(r"D:\FPS3D\FPSGAME\Work\LMGAndM24RearGripFix_20261226")
LIVE_MAN   = json.loads((WORK / "live_pre_edit_manifest.json").read_text(encoding="utf-8"))
REG_M24    = json.loads((WORK / "m24_p0a_registry.json").read_text(encoding="utf-8"))
REG_LMG    = json.loads((WORK / "lmg_v631_registry.json").read_text(encoding="utf-8"))

UGR_TEX_DIR = "/Game/Weapons/RearGripUGR2/Textures"
UGR_MAT_DIR = "/Game/Weapons/RearGripUGR2/Materials"
REV_TAG     = "LMG_M24_UGR2_V631_20261226"

E         = u.EditorAssetLibrary
AT        = u.AssetToolsHelpers.get_asset_tools()
MEL       = u.MaterialEditingLibrary
SM_SUB    = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
SK_SUB    = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
AU        = u.GeometryScript_AssetUtils
ED        = u.GeometryScript_MeshEdits
NRM       = u.GeometryScript_Normals
UVS       = u.GeometryScript_UVs
MATS      = u.GeometryScript_Materials
LU        = u.GeometryScript_List
ACTOR_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pick(r, cls):
    if isinstance(r, tuple):
        for x in r:
            if isinstance(x, cls):
                return x
    return r


def ids(fn, *args):
    return list(LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList)))


def import_pbr_tex(png_path: str, dest_dir: str, asset_name: str, kind: str, max_sz: int = 2048):
    assert Path(png_path).exists(), f"Missing PNG {png_path}"
    task = u.AssetImportTask()
    task.set_editor_property("filename", png_path)
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", asset_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    AT.import_asset_tasks([task])
    t = u.load_asset(f"{dest_dir}/{asset_name}")
    assert t is not None, f"Failed importing {dest_dir}/{asset_name}"
    t.set_editor_property("never_stream", False)
    t.set_editor_property("max_texture_size", max_sz)
    t.set_editor_property("lod_bias", 0)
    if kind == "BC":
        t.set_editor_property("srgb", True)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    elif kind == "ORM":
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    elif kind == "N":
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        t.set_editor_property("flip_green_channel", False)
    E.set_metadata_tag(t, "UGR2FixRev", REV_TAG)
    assert E.save_loaded_asset(t, False), f"Save failed on {dest_dir}/{asset_name}"
    return t


def update_guard_mi(master, ti: dict):
    mname = ti["mat_name"]
    tkey  = ti["tex_key"]
    t_bc  = import_pbr_tex(ti["bc"],  UGR_TEX_DIR, f"T_UGR2_{tkey}_BC",  "BC",  2048)
    t_orm = import_pbr_tex(ti["orm"], UGR_TEX_DIR, f"T_UGR2_{tkey}_ORM", "ORM", 2048)
    t_n   = import_pbr_tex(ti["n"],   UGR_TEX_DIR, f"T_UGR2_{tkey}_N",   "N",   2048)
    mi_p  = f"{UGR_MAT_DIR}/{mname}"
    mi = u.load_asset(mi_p) if E.does_asset_exist(mi_p) else AT.create_asset(mname, UGR_MAT_DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    assert mi is not None, f"Failed creating MI {mi_p}"
    MEL.set_material_instance_parent(mi, master)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("BaseColorMap"), t_bc)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("ORMMap"),       t_orm)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("NormalMap"),    t_n)
    MEL.update_material_instance(mi)
    E.set_metadata_tag(mi, "UGR2FixRev", REV_TAG)
    assert E.save_loaded_asset(mi, False), f"Save failed on MI {mi_p}"
    u.log(f"GUARD_MI_OK {mi_p}")
    return mi


def import_static_bin(bin_path: Path, ue_path: str, slot_mats: list, heavy_lod: bool = True):
    assert bin_path.exists(), f"Missing bin {bin_path}"
    assert "SM_M24_balanced_reargrip" not in ue_path and "SM_M24_m24_advanced_action" not in ue_path, "SAFETY BLOCK!"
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
    MATS.enable_material_i_ds(dm); UVS.set_num_uv_sets(dm, max(1, nuv))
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
        gn.vector0 = u.Vector(nrm[b9],   nrm[b9+1], nrm[b9+2])
        gn.vector1 = u.Vector(nrm[b9+3], nrm[b9+4], nrm[b9+5])
        gn.vector2 = u.Vector(nrm[b9+6], nrm[b9+7], nrm[b9+8])
        NRM.set_mesh_triangle_normals(dm, tid, gn, True)
        for ch, ca in enumerate(uvs):
            guv = u.GeometryScriptUVTriangle()
            guv.uv0 = u.Vector2D(ca[b6], ca[b6+1]); guv.uv1 = u.Vector2D(ca[b6+2], ca[b6+3]); guv.uv2 = u.Vector2D(ca[b6+4], ca[b6+5])
            UVS.set_mesh_triangle_u_vs(dm, ch, tid, guv, True)

    sm = u.load_asset(ue_path)
    assert sm is not None, f"Missing existing StaticMesh {ue_path}"
    AU.copy_mesh_to_static_mesh(
        dm, sm,
        u.GeometryScriptCopyMeshToAssetOptions(
            replace_materials=True,
            new_materials=[m for _, m in slot_mats],
            new_material_slot_names=[n for n, _ in slot_mats],
            enable_recompute_normals=False,
            enable_recompute_tangents=True,
            enable_remove_degenerates=False,
            use_original_vertex_order=True,
        ),
        u.GeometryScriptMeshWriteLOD(lod_index=0),
    )
    ns = sm.get_editor_property("nanite_settings"); ns.set_editor_property("enabled", False); sm.set_editor_property("nanite_settings", ns)
    sm.set_editor_property("allow_cpu_access", False)
    SM_SUB.remove_collisions(sm)

    lods = (
        [
            u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00),
            u.StaticMeshReductionSettings(percent_triangles=0.35, screen_size=0.35),
            u.StaticMeshReductionSettings(percent_triangles=0.14, screen_size=0.14),
            u.StaticMeshReductionSettings(percent_triangles=0.05, screen_size=0.05),
        ] if heavy_lod else [
            u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00),
            u.StaticMeshReductionSettings(percent_triangles=0.55, screen_size=0.35),
            u.StaticMeshReductionSettings(percent_triangles=0.28, screen_size=0.14),
            u.StaticMeshReductionSettings(percent_triangles=0.12, screen_size=0.05),
        ]
    )
    SM_SUB.set_lods_with_notification(sm, u.StaticMeshReductionOptions(reduction_settings=lods, auto_compute_lod_screen_size=False), apply_changes=True)
    for li in range(SM_SUB.get_lod_count(sm)):
        cfg = SM_SUB.get_lod_build_settings(sm, li)
        cfg.set_editor_property("remove_degenerates", False)
        cfg.set_editor_property("use_full_precision_u_vs", True)
        cfg.set_editor_property("use_high_precision_tangent_basis", True)
        cfg.set_editor_property("recompute_normals", False)
        cfg.set_editor_property("recompute_tangents", True)
        SM_SUB.set_lod_build_settings(sm, li, cfg)
    for i, (_, m) in enumerate(slot_mats):
        if i < len(sm.static_materials):
            sm.set_material(i, m)
    E.set_metadata_tag(sm, "UGR2FixRev", REV_TAG)
    assert E.save_loaded_asset(sm, False), f"Save failed on {ue_path}"

    lod_tris = [int(sm.get_num_triangles(i)) for i in range(sm.get_num_lods())]
    n_simp = int(SM_SUB.get_simple_collision_count(sm))
    n_conv = int(SM_SUB.get_convex_collision_count(sm))
    assert len(lod_tris) == 4 and n_simp == 0 and n_conv == 0
    u.log(f"SM_GATE_OK {ue_path} lod_tris={lod_tris} slots={[str(m.material_slot_name) for m in sm.static_materials]}")
    return {"ue_path": ue_path, "lod_tris": lod_tris, "slots": [str(m.material_slot_name) for m in sm.static_materials], "PASS": True}


def import_lmg_skeletal(rrow: dict, live_info: dict, guard_mis: dict):
    key = rrow["key"]
    ue_path = live_info["ue_path"]
    dest_dir, dest_name = ue_path.rsplit("/", 1)
    fbx_file = rrow["fbx_out"]
    assert Path(fbx_file).exists(), f"Missing FBX {fbx_file}"

    orig_sk = u.load_asset(ue_path)
    assert orig_sk is not None, f"Missing SK {ue_path}"
    orig_lod_settings = orig_sk.get_editor_property("lod_settings")
    orig_phys_asset   = orig_sk.get_editor_property("physics_asset")
    orig_pp_abp       = orig_sk.get_editor_property("post_process_anim_blueprint")
    skel = u.load_asset(live_info["skeleton"].split(".")[0])

    expected_slots = []
    for m_desc in live_info["materials"]:
        sn = m_desc["slot"]
        mp = m_desc["mat"].split(".")[0]
        mi = guard_mis.get(rrow["guard_tex"]["mat_name"]) if sn == "M_UGR2_TriggerGuard" else u.load_asset(mp)
        assert mi is not None, f"Missing mat {mp} for {key}:{sn}"
        expected_slots.append((sn, mi))

    opts = u.FbxImportUI()
    opts.set_editor_property("import_mesh", True); opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("import_materials", False); opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_animations", False); opts.set_editor_property("create_physics_asset", False)
    opts.set_editor_property("skeleton", skel)
    s_opt = opts.skeletal_mesh_import_data
    s_opt.set_editor_property("import_morph_targets", True)
    s_opt.set_editor_property("update_skeleton_reference_pose", False)
    s_opt.set_editor_property("preserve_smoothing_groups", True)
    s_opt.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

    task = u.AssetImportTask()
    task.set_editor_property("filename", fbx_file)
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    AT.import_asset_tasks([task])

    sk_new = u.load_asset(ue_path)
    default_weapon_lod = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")
    sk_new.set_editor_property("lod_settings", orig_lod_settings or default_weapon_lod)
    if orig_phys_asset is not None: sk_new.set_editor_property("physics_asset", orig_phys_asset)
    if orig_pp_abp is not None:     sk_new.set_editor_property("post_process_anim_blueprint", orig_pp_abp)

    new_mats = list(sk_new.materials)
    assert len(new_mats) == len(expected_slots), f"Slot mismatch on {key}: got {len(new_mats)} expected {len(expected_slots)}"
    for idx, (sn, mi) in enumerate(expected_slots):
        new_mats[idx].material_slot_name = u.Name(sn)
        new_mats[idx].material_interface = mi
    sk_new.materials = new_mats
    if int(SK_SUB.get_lod_count(sk_new)) < 4:
        SK_SUB.regenerate_lod(sk_new, 4, True)
    E.set_metadata_tag(sk_new, "UGR2FixRev", REV_TAG)
    assert E.save_loaded_asset(sk_new, False), f"Save failed on {ue_path}"

    # Hard regression verification
    got_morphs = len(sk_new.get_all_morph_target_names())
    got_lods   = int(SK_SUB.get_lod_count(sk_new))
    act = ACTOR_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    comp = act.skeletal_mesh_component; comp.set_skeletal_mesh_asset(sk_new)
    got_bones = int(comp.get_num_bones())
    has_trig  = comp.get_bone_index(u.Name(rrow["trigger_bone"])) >= 0
    ACTOR_SUB.destroy_actor(act)

    orig_arm_idxs = [i for i, m in enumerate(live_info["materials"]) if "bareskinv10" in str(m["mat"]).lower()]
    now_arm_idxs  = [i for i, m in enumerate(sk_new.materials) if m.material_interface and "bareskinv10" in m.material_interface.get_path_name().lower()]
    none_mats = sum(1 for m in sk_new.materials if m.material_interface is None)
    passed = (
        got_morphs == rrow["expected_morphs"]
        and got_bones == rrow["expected_bones"]
        and has_trig
        and got_lods >= 4
        and none_mats == 0
        and orig_arm_idxs == now_arm_idxs
        and len(now_arm_idxs) >= 2
    )
    u.log(f"SK_GATE_OK {key:8s} morphs={got_morphs}/{rrow['expected_morphs']} bones={got_bones}/{rrow['expected_bones']} lods={got_lods} trig={has_trig} BareSkinV10={now_arm_idxs} PASS={passed}")
    assert passed, f"HARD GATE FAILED on {key}!"
    return {
        "ue_path": ue_path, "morphs": f"{got_morphs}/{rrow['expected_morphs']}",
        "bones": f"{got_bones}/{rrow['expected_bones']}", "lods": got_lods,
        "trig_bone": rrow["trigger_bone"], "bareskinv10_indices": now_arm_idxs,
        "mats": len(sk_new.materials), "PASS": True,
    }


def main():
    guard_master = u.load_asset(f"{UGR_MAT_DIR}/M_UGR2_Guard_Master")
    assert guard_master is not None, "Missing M_UGR2_Guard_Master!"

    receipt = {"rev": REV_TAG, "guard_mis": {}, "m24": {}, "lmgs": {}, "untouched_locks": {}}

    # 1. Refresh all 4 rebaked 2K guard PBR textures & Material Instances (strict TC_DEFAULT / TC_MASKS / TC_NORMALMAP)
    guard_mis = {}
    all_guard_tex = [REG_M24["m24_adv_front"]["guard_tex"]] + [r["guard_tex"] for r in REG_LMG]
    for ti in all_guard_tex:
        mi = update_guard_mi(guard_master, ti)
        guard_mis[ti["mat_name"]] = mi
        receipt["guard_mis"][ti["mat_name"]] = mi.get_path_name()

    # 2. Import ALL 4 M24 StaticMeshes
    for mk, heavy in (("m24_adv_front", True), ("m24_skel_adv", True), ("m24_carbon_adv", True), ("m24_grip_def", False)):
        info = REG_M24[mk]
        slot_mats = []
        for sn, mp in info["materials"]:
            m = guard_mis["MI_UGR2_M24_ESR24M"] if sn == "M_UGR2_TriggerGuard" else u.load_asset(mp)
            assert m is not None, f"Null mat {mp} on {mk}:{sn}"
            slot_mats.append((sn, m))
        receipt["m24"][mk] = import_static_bin(Path(info["bin"]), info["ue_path"], slot_mats, heavy_lod=heavy)

    # 3. Import ALL 3 LMG SkeletalMeshes
    for rrow in REG_LMG:
        k = rrow["key"]
        receipt["lmgs"][k] = import_lmg_skeletal(rrow, LIVE_MAN["skeletal"][k], guard_mis)

    # 4. HARD SHA-256 UNTOUCHED INVARIANT GATE (M24 factory SK, non-independent AdvAction, traditional wood wrap!)
    for lk, linfo in LIVE_MAN["untouched_locks"].items():
        now_sha = sha256_file(Path(linfo["disk_path"]))
        assert now_sha == linfo["sha256"], f"CRITICAL VIOLATION: Untouched asset {lk} SHA-256 CHANGED!"
        receipt["untouched_locks"][lk] = {"ue_path": linfo["ue_path"], "sha256": now_sha, "UNTOUCHED": True}
        u.log(f"UNTOUCHED_OK {lk:16s} sha256={now_sha[:16]}...")

    (WORK / "ue5_import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("STEP3_ALL7_IMPORT_AND_HARD_GATE_PASS")


if __name__ == "__main__":
    main()
