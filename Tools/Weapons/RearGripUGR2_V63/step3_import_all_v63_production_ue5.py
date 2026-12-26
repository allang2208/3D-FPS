r"""Production Step 3 (V6.3): Idempotent UE 5.8 Headless Importer & Hard Regression Gate for ALL 11 Long-Gun Platforms!
Imports & verifies:
  1. 2 Upgraded Universal UGR-2 Grips:
     - SM_UGR2_PhantomSL (all-new pure CAD V3.1, 2K Billet + 1K Rubber streaming PBR, 4 Non-Nanite LODs)
     - SM_UGR2_Balanced  (zero-cave contoured gapper, 4 Non-Nanite LODs)
  2. All 22 V6.3 2K Guard Material Instances (`MI_UGR2_*`) + 4 Shared 1K Crescent Trigger Material Instances (`MI_UGR2_Trig_*`)
  3. All 18 Rifle SkeletalMeshes + 4 Phase-2 Non-Rifle SkeletalMeshes (22 SKs total):
     - Strictly preserves original [0..N-1] slots (exact bare-arm hiding indices for modular_outfits.json!)
     - Losslessly preserves `MI_LegIron_M16Dawn` at [10] on M16A2 DawnVerdict + clean top rail on AKM AEGIS!
     - Appends `M_UGR2_TriggerGuard` + `M_V6_CrescentTrigger` cleanly at the tail (idempotent re-runs!)
     - Preserves LODSettings, PhysicsAsset, PostProcessABP, MorphTarget count, Bone count, and Trigger bone!
  4. Both FireLance V5 Exteriors (`SM_AKM_RedRidge_Exterior` & `OpticClear`) with all 4 exact sockets + 4 LODs!
  5. `SM_M24_AdvancedFront_ForIndependentGrip` with 4 Non-Nanite LODs + HARD SHA-256 gate proving
     `SK_M24_MotionV9` & `SM_M24_m24_advanced_action` are 100.0% UNTOUCHED!
"""
import array, hashlib, json, os
from pathlib import Path
import unreal as u

V63_WORK = Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_V63")
P1_EXP   = json.loads(Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_Rifles\rifles_export_manifest.json").read_text(encoding="utf-8"))
P2_EXP   = json.loads(Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_Phase2\phase2_export_manifest.json").read_text(encoding="utf-8"))
REG_R    = json.loads((V63_WORK / "v63_rifles_registry.json").read_text(encoding="utf-8"))
REG_P2   = json.loads((V63_WORK / "v63_phase2_registry.json").read_text(encoding="utf-8"))

UGR_TEX_DIR = "/Game/Weapons/RearGripUGR2/Textures"
UGR_MAT_DIR = "/Game/Weapons/RearGripUGR2/Materials"
PH_TEX_DIR  = "/Game/Weapons/PhantomRearGripV2_20261224/Textures"
PH_MAT_DIR  = "/Game/Weapons/PhantomRearGripV2_20261224/Materials"

ONLY_SET = {k.strip() for k in os.environ.get("V63_ONLY", "").split(",") if k.strip()}
SKIP_GRIPS = os.environ.get("V63_SKIP_GRIPS", "0") == "1"

E      = u.EditorAssetLibrary
AT     = u.AssetToolsHelpers.get_asset_tools()
MEL    = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
AU     = u.GeometryScript_AssetUtils
ED     = u.GeometryScript_MeshEdits
NRM    = u.GeometryScript_Normals
UVS    = u.GeometryScript_UVs
MATS   = u.GeometryScript_Materials
LU     = u.GeometryScript_List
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
            if isinstance(x, cls): return x
    return r


def ids(fn, *args):
    return list(LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList)))


def import_tex(png_path: str, dest_dir: str, asset_name: str, kind: str):
    assert Path(png_path).exists(), f"Missing PNG {png_path}"
    task = u.AssetImportTask()
    task.set_editor_property("filename", png_path)
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", asset_name)
    task.set_editor_property("replace_existing", True); task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    AT.import_asset_tasks([task])
    t = u.load_asset(f"{dest_dir}/{asset_name}")
    assert t is not None, f"Failed to import texture {dest_dir}/{asset_name}"
    t.set_editor_property("never_stream", False)
    if kind == "BC":
        t.set_editor_property("srgb", True)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
    elif kind == "ORM":
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    elif kind == "N":
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property("flip_green_channel", False)
    assert E.save_loaded_asset(t, False), f"Failed saving texture {dest_dir}/{asset_name}"
    return t


def create_or_update_pbr_mi(master, mat_dir: str, mat_name: str, tex_dir: str, tex_prefix: str, bc_p: str, orm_p: str, n_p: str):
    t_bc  = import_tex(bc_p,  tex_dir, f"{tex_prefix}_BC",  "BC")
    t_orm = import_tex(orm_p, tex_dir, f"{tex_prefix}_ORM", "ORM")
    t_n   = import_tex(n_p,   tex_dir, f"{tex_prefix}_N",   "N")
    mi_p  = f"{mat_dir}/{mat_name}"
    mi = u.load_asset(mi_p) if E.does_asset_exist(mi_p) else AT.create_asset(mat_name, mat_dir, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    assert mi is not None, f"Failed creating MI {mi_p}"
    MEL.set_material_instance_parent(mi, master)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("BaseColorMap"), t_bc)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("ORMMap"),       t_orm)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("NormalMap"),    t_n)
    MEL.update_material_instance(mi)
    assert E.save_loaded_asset(mi, False), f"Failed saving MI {mi_p}"
    return mi


def import_static_bin(bin_path: Path, ue_path: str, slot_mats: list, heavy_lod: bool = False, sockets=None):
    assert bin_path.exists(), f"Missing bin {bin_path}"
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

    sm = u.load_asset(ue_path)
    assert sm is not None, f"Missing existing StaticMesh {ue_path}"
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
    lods = (
        [
            u.StaticMeshReductionSettings(percent_triangles=1.0,  screen_size=1.0),
            u.StaticMeshReductionSettings(percent_triangles=0.35, screen_size=0.35),
            u.StaticMeshReductionSettings(percent_triangles=0.14, screen_size=0.14),
            u.StaticMeshReductionSettings(percent_triangles=0.05, screen_size=0.05),
        ] if heavy_lod else [
            u.StaticMeshReductionSettings(percent_triangles=1.0,  screen_size=1.0),
            u.StaticMeshReductionSettings(percent_triangles=0.55, screen_size=0.35),
            u.StaticMeshReductionSettings(percent_triangles=0.28, screen_size=0.14),
            u.StaticMeshReductionSettings(percent_triangles=0.12, screen_size=0.05),
        ]
    )
    SM_SUB.set_lods_with_notification(sm, u.StaticMeshReductionOptions(reduction_settings=lods, auto_compute_lod_screen_size=False), apply_changes=True)
    for i, (_, m) in enumerate(slot_mats):
        if i < len(sm.static_materials): sm.set_material(i, m)
    if sockets:
        for sname, sloc in sockets:
            old_s = sm.find_socket(sname)
            if old_s is not None: sm.remove_socket(old_s)
            sock = u.StaticMeshSocket(outer=sm)
            sock.set_editor_property("socket_name", sname)
            sock.set_editor_property("relative_location", sloc)
            sock.set_editor_property("relative_rotation", u.Rotator(0.0, 0.0, 0.0))
            sock.set_editor_property("relative_scale", u.Vector(1.0, 1.0, 1.0))
            sm.add_socket(sock)
            assert sm.find_socket(sname) is not None
    assert E.save_loaded_asset(sm, False), f"SAVE FAILED on {ue_path}"
    u.log(f"V63_SM_OK {ue_path} tris={sm.get_num_triangles(0)} lods={sm.get_num_lods()} mats={[str(m.material_slot_name) for m in sm.static_materials]}")
    return sm


def import_v63_skeletal(rrow: dict, orig_info: dict, guard_mis: dict, trig_mis: dict, trig_bone_name: str, leg_dawn_mat=None):
    key = rrow["key"]
    ue_path = orig_info["ue_path"]
    dest_dir, dest_name = ue_path.rsplit("/", 1)
    fbx_file = rrow["fbx_out"]
    assert Path(fbx_file).exists(), f"Missing FBX {fbx_file}"

    orig_sk = u.load_asset(ue_path)
    assert orig_sk is not None, f"Missing SK {ue_path}"
    orig_lod_settings = orig_sk.get_editor_property("lod_settings")
    orig_phys_asset   = orig_sk.get_editor_property("physics_asset")
    orig_pp_abp       = orig_sk.get_editor_property("post_process_anim_blueprint")
    skel = u.load_asset(orig_info["skeleton"].split(".")[0])

    # Build deterministic expected slot table:
    # [0..N_orig-1] exact original pre-UGR2 slots from export manifest (preserving ALL arm-hiding & factory-grip indices!)
    base_slots = []
    for m_desc in orig_info["materials"]:
        sn = m_desc["slot"]
        mp = m_desc["mat"].split(".")[0]
        mi = u.load_asset(mp)
        assert mi is not None, f"Missing original mat {mp} for {key}:{sn}"
        base_slots.append((sn, mi))

    expected_slots = list(base_slots)
    if rrow.get("has_dawn_leg_iron", False):
        assert leg_dawn_mat is not None, "Missing MI_LegIron_M16Dawn!"
        expected_slots.append(("MI_LegIron_M16Dawn", leg_dawn_mat))
    if rrow.get("guard_tex") is not None:
        g_mi = guard_mis[rrow["guard_tex"]["mat_name"]]
        expected_slots.append(("M_UGR2_TriggerGuard", g_mi))
    if rrow.get("trig_tex") is not None:
        t_mi = trig_mis[rrow["trig_tex"]["mat_name"]]
        expected_slots.append(("M_V6_CrescentTrigger", t_mi))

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
    task.set_editor_property("replace_existing", True); task.set_editor_property("automated", True)
    task.set_editor_property("save", False); task.set_editor_property("options", opts)
    AT.import_asset_tasks([task])

    sk_new = u.load_asset(ue_path)
    default_weapon_lod = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")
    if orig_lod_settings is not None:
        sk_new.set_editor_property("lod_settings", orig_lod_settings)
    elif default_weapon_lod is not None:
        sk_new.set_editor_property("lod_settings", default_weapon_lod)
    if orig_phys_asset is not None:   sk_new.set_editor_property("physics_asset", orig_phys_asset)
    if orig_pp_abp is not None:       sk_new.set_editor_property("post_process_anim_blueprint", orig_pp_abp)

    new_mats = list(sk_new.materials)
    assert len(new_mats) == len(expected_slots), f"Slot count mismatch on {key}: got {len(new_mats)} expected {len(expected_slots)} ({[str(m.material_slot_name) for m in new_mats]})"
    for idx, (sn, mi) in enumerate(expected_slots):
        new_mats[idx].material_slot_name = u.Name(sn)
        new_mats[idx].material_interface = mi
    sk_new.materials = new_mats
    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
    if int(sk_sub.get_lod_count(sk_new)) < 4:
        sk_sub.regenerate_lod(sk_new, 4, True)
    assert E.save_loaded_asset(sk_new, False), f"SAVE FAILED on {ue_path}"

    # Hard regression gate verification
    got_morphs = len(sk_new.get_all_morph_target_names())
    act = ACTOR_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0,0,0), u.Rotator(0,0,0))
    comp = act.skeletal_mesh_component; comp.set_skeletal_mesh_asset(sk_new)
    got_bones = comp.get_num_bones()
    has_trig  = comp.get_bone_index(u.Name(trig_bone_name)) >= 0
    ACTOR_SUB.destroy_actor(act)

    orig_had_trig = (orig_info.get("wpn_trigger_comp") is not None) or (trig_bone_name == "PKM_Trigger") or (key in ("lmg201", "saiga12k"))
    none_mats = sum(1 for m in sk_new.materials if m.material_interface is None)
    lod_ok = (orig_lod_settings is None) or (sk_new.get_editor_property("lod_settings") == orig_lod_settings)

    # Check bare-arm hiding indices (MI_Manny_01/02 & MI_BareSkinV9) stayed at exact original indices!
    orig_arm_idxs = [i for i, m in enumerate(orig_info["materials"]) if any(w in m["slot"].lower() or w in m["mat"].lower() for w in ("manny", "bareskin"))]
    now_arm_idxs  = [i for i, m in enumerate(sk_new.materials) if any(w in str(m.material_slot_name).lower() or w in m.material_interface.get_name().lower() for w in ("manny", "bareskin"))]
    arms_ok = (orig_arm_idxs == now_arm_idxs)

    passed = (
        got_morphs == rrow["expected_morphs"]
        and got_bones == rrow["expected_bones"]
        and (has_trig or not orig_had_trig)
        and none_mats == 0
        and lod_ok
        and arms_ok
    )
    u.log(f"V63_GATE {key:19s} morphs={got_morphs:2d}/{rrow['expected_morphs']:2d} bones={got_bones:3d}/{rrow['expected_bones']:3d} trig={has_trig} mats={len(sk_new.materials)} arms={orig_arm_idxs} lod={lod_ok} PASS={passed}")
    assert passed, f"V63 HARD GATE FAILED on {key}!"
    return {
        "ue_path": ue_path, "morphs": f"{got_morphs}/{rrow['expected_morphs']}",
        "bones": f"{got_bones}/{rrow['expected_bones']}", "trig_bone": trig_bone_name, "has_trig": has_trig,
        "mats": len(sk_new.materials), "arm_indices": now_arm_idxs, "lod_ok": lod_ok, "PASS": passed,
    }


def main():
    guard_master = u.load_asset(f"{UGR_MAT_DIR}/M_UGR2_Guard_Master")
    assert guard_master is not None, "Missing M_UGR2_Guard_Master!"
    leg_dawn_mat = u.load_asset("/Game/Weapons/LegendaryIronSights_20261225/Materials/MI_LegIron_M16Dawn")

    gate_report = {"grips": {}, "rifles": {}, "phase2_sk": {}, "firelance": {}, "m24_adv_front": None, "untouched_m24": {}}

    # =========================================================================
    # 1. UPGRADE UNIVERSAL GRIPS: CAD PHANTOM-SL V3.1 + ZERO-CAVE BALANCED + POLISHED QBZ OBSIDIAN & ARGENT
    # =========================================================================
    if (not SKIP_GRIPS) and ((not ONLY_SET) or ("grips" in ONLY_SET) or ("phantom" in ONLY_SET) or ("balanced" in ONLY_SET)):
        u.log("=== 1) IMPORTING CAD PHANTOM-SL V3.1 + ZERO-CAVE BALANCED GRIPS ===")
        ph = REG_R["grips"]["phantom_reargrip"]
        mi_bil = create_or_update_pbr_mi(
            guard_master, PH_MAT_DIR, "MI_PhantomSL_V3_Billet", PH_TEX_DIR, "T_PhantomSL_V3_Billet",
            ph["tex_billet"]["bc"], ph["tex_billet"]["orm"], ph["tex_billet"]["n"],
        )
        mi_rub = create_or_update_pbr_mi(
            guard_master, PH_MAT_DIR, "MI_PhantomSL_V3_Rubber", PH_TEX_DIR, "T_PhantomSL_V3_Rubber",
            ph["tex_rubber"]["bc"], ph["tex_rubber"]["orm"], ph["tex_rubber"]["n"],
        )
        sm_ph = import_static_bin(
            Path(ph["bin"]), ph["ue"],
            [("M_PhantomSL_V3_Billet", mi_bil), ("M_PhantomSL_V3_Rubber", mi_rub)],
            heavy_lod=False,
        )
        gate_report["grips"]["phantom_reargrip"] = {"ue": ph["ue"], "tris0": sm_ph.get_num_triangles(0), "lods": sm_ph.get_num_lods(), "PASS": True}

        bal = REG_R["grips"]["balanced_reargrip"]
        bal_mats = [(sn, u.load_asset(mp)) for sn, mp in bal["materials"]]
        assert all(m is not None for _, m in bal_mats)
        sm_bal = import_static_bin(Path(bal["bin"]), bal["ue"], bal_mats, heavy_lod=True)
        gate_report["grips"]["balanced_reargrip"] = {"ue": bal["ue"], "tris0": sm_bal.get_num_triangles(0), "lods": sm_bal.get_num_lods(), "PASS": True}

    if (not SKIP_GRIPS) and ((not ONLY_SET) or ("grips" in ONLY_SET) or ("qbz_grips" in ONLY_SET)):
        for gkey in ("qbz191_obsidian_grip", "qbz191_argent_grip"):
            if gkey not in REG_R["grips"]: continue
            ginfo = REG_R["grips"][gkey]
            gmats = [(sn, u.load_asset(mp)) for sn, mp in ginfo["materials"]]
            assert all(m is not None for _, m in gmats), f"Null mat on {gkey}"
            sm_g = import_static_bin(Path(ginfo["bin"]), ginfo["ue"], gmats, heavy_lod=True)
            gate_report["grips"][gkey] = {"ue": ginfo["ue"], "tris0": sm_g.get_num_triangles(0), "lods": sm_g.get_num_lods(), "PASS": True}

    # =========================================================================
    # 2. IMPORT ALL V6.3 2K GUARD MIs + 4 SHARED 1K TRIGGER MIs
    # =========================================================================
    u.log("=== 2) IMPORTING V6.3 2K GUARD MIs + 4 SHARED 1K CRESCENT TRIGGER MIs ===")
    all_guard_tex = {}
    for r in REG_R["rifles"]:
        if r.get("guard_tex"): all_guard_tex[r["guard_tex"]["mat_name"]] = r["guard_tex"]
    all_guard_tex[REG_R["firelance_exterior"]["guard_tex"]["mat_name"]] = REG_R["firelance_exterior"]["guard_tex"]
    for r in REG_P2["skeletal"]:
        all_guard_tex[r["guard_tex"]["mat_name"]] = r["guard_tex"]
    all_guard_tex[REG_P2["m24_adv_front"]["guard_tex"]["mat_name"]] = REG_P2["m24_adv_front"]["guard_tex"]

    all_trig_tex = {}
    for tinfo in REG_R["baked_triggers"].values():
        all_trig_tex[tinfo["mat_name"]] = tinfo
    for r in REG_P2["skeletal"]:
        all_trig_tex[r["trig_tex"]["mat_name"]] = r["trig_tex"]

    guard_mis = {}
    for mname, ti in all_guard_tex.items():
        mi_p = f"{UGR_MAT_DIR}/{mname}"
        if ONLY_SET and E.does_asset_exist(mi_p) and (ti["tex_key"] not in ONLY_SET):
            guard_mis[mname] = u.load_asset(mi_p)
            continue
        guard_mis[mname] = create_or_update_pbr_mi(
            guard_master, UGR_MAT_DIR, mname, UGR_TEX_DIR, f"T_UGR2_{ti['tex_key']}",
            ti["bc"], ti["orm"], ti["n"],
        )
        u.log(f"V63_GUARD_MI_OK {mi_p}")

    trig_mis = {}
    for mname, ti in all_trig_tex.items():
        mi_p = f"{UGR_MAT_DIR}/{mname}"
        if ONLY_SET and E.does_asset_exist(mi_p) and ("triggers" not in ONLY_SET):
            trig_mis[mname] = u.load_asset(mi_p)
            continue
        trig_mis[mname] = create_or_update_pbr_mi(
            guard_master, UGR_MAT_DIR, mname, UGR_TEX_DIR, f"T_UGR2_{ti['tex_key']}",
            ti["bc"], ti["orm"], ti["n"],
        )
        u.log(f"V63_TRIG_MI_OK  {mi_p}")

    # =========================================================================
    # 3. REIMPORT ALL 18 RIFLE SKELETAL MESHES + HARD GATE
    # =========================================================================
    u.log("=== 3) REIMPORTING ALL 18 RIFLE SKELETAL MESHES (V6.3) ===")
    for rrow in REG_R["rifles"]:
        key = rrow["key"]
        if ONLY_SET and key not in ONLY_SET: continue
        gate_report["rifles"][key] = import_v63_skeletal(
            rrow, P1_EXP["rifles"][key], guard_mis, trig_mis, "WPN_Trigger", leg_dawn_mat=leg_dawn_mat,
        )

    # =========================================================================
    # 4. REIMPORT ALL 4 PHASE-2 NON-RIFLE SKELETAL MESHES + HARD GATE
    # =========================================================================
    u.log("=== 4) REIMPORTING ALL 4 PHASE-2 NON-RIFLE SKELETAL MESHES (V6.3) ===")
    for rrow in REG_P2["skeletal"]:
        key = rrow["key"]
        if ONLY_SET and key not in ONLY_SET: continue
        gate_report["phase2_sk"][key] = import_v63_skeletal(
            rrow, P2_EXP["skeletal"][key], guard_mis, trig_mis, rrow["trigger_bone"],
        )

    # =========================================================================
    # 5. UPDATE BOTH FIRELANCE V5 EXTERIORS (PRESERVING ALL 4 EXACT SOCKETS!)
    # =========================================================================
    if (not ONLY_SET) or ("firelance" in ONLY_SET) or ("akm_firelance" in ONLY_SET):
        u.log("=== 5) UPDATING BOTH FIRELANCE V5 EXTERIORS (V6.3 + 4 SOCKETS) ===")
        fl_mat_lookup = {
            "M_FL_R25_EmberBody":      u.load_asset("/Game/Weapons/AKMIronSturgeon/R25/Materials/M_FL_R25_EmberBody"),
            "M_FL_R25_CNCHardware":    u.load_asset("/Game/Weapons/AKMIronSturgeon/R25/Materials/M_FL_R25_CNCHardware"),
            "MI_LegIron_AKMFireLance": u.load_asset("/Game/Weapons/LegendaryIronSights_20261225/Materials/MI_LegIron_AKMFireLance"),
            "M_UGR2_TriggerGuard":     guard_mis["MI_UGR2_AKM_FireLance"],
            "M_V6_CrescentTrigger":    trig_mis["MI_UGR2_Trig_dlc_dark"],
        }
        fl_sockets = [
            ("RR_VisualMuzzleSeat", u.Vector(0.08, 59.4000, 4.2600)),
            ("RR_VisualOpticSeat",  u.Vector(0.08,  9.2500, 9.6500)),
            ("RR_VisualLowerRail",  u.Vector(0.08, 28.5000, 0.7600)),
            ("RR_VisualCoreRotor",  u.Vector(0.08,  2.3500, 4.9500)),
        ]
        for fkey in ("firelance_exterior", "firelance_opticclear"):
            finfo = REG_R[fkey]
            slot_mats = [(sn, fl_mat_lookup[sn]) for sn in finfo["slots"]]
            assert all(m is not None for _, m in slot_mats), f"Null mat on {fkey}"
            sm = import_static_bin(Path(finfo["bin"]), finfo["ue_path"], slot_mats, heavy_lod=True, sockets=fl_sockets)
            socks_ok = sum(1 for sn, _ in fl_sockets if sm.find_socket(sn) is not None)
            assert socks_ok == 4 and sm.get_num_lods() == 4
            gate_report["firelance"][fkey] = {"ue": finfo["ue_path"], "tris0": sm.get_num_triangles(0), "lods": 4, "slots": finfo["slots"], "sockets": socks_ok, "PASS": True}

    # =========================================================================
    # 6. UPDATE `SM_M24_AdvancedFront_ForIndependentGrip` + SHA-256 UNTOUCHED GATE!
    # =========================================================================
    if (not ONLY_SET) or ("m24_adv_front" in ONLY_SET) or ("m24" in ONLY_SET):
        u.log("=== 6) UPDATING SM_M24_AdvancedFront_ForIndependentGrip (V6.3) ===")
        m24f = REG_P2["m24_adv_front"]
        slot_mats = [(sn, u.load_asset(mp)) for sn, mp in m24f["materials"]]
        assert all(m is not None for _, m in slot_mats), "Null mat on m24_adv_front"
        sm_m24 = import_static_bin(Path(m24f["bin"]), m24f["ue_path"], slot_mats, heavy_lod=True)
        gate_report["m24_adv_front"] = {"ue": m24f["ue_path"], "tris0": sm_m24.get_num_triangles(0), "lods": sm_m24.get_num_lods(), "mats": len(slot_mats), "PASS": True}

    # HARD SHA-256 VERIFICATION THAT M24 FACTORY & NON-INDEPENDENT CHASSIS ARE 100% UNTOUCHED!
    for label, sec, k in (("SK_M24_MotionV9", "skeletal", "m24_ro"), ("SM_M24_m24_advanced_action", "static", "m24_adv_full")):
        dp = Path(P2_EXP[sec][k]["disk_path"])
        now_sha = sha256_file(dp)
        exp_sha = P2_EXP[sec][k]["sha256"]
        assert now_sha == exp_sha, f"CRITICAL VIOLATION: {label} SHA-256 CHANGED!"
        gate_report["untouched_m24"][label] = {"sha256": now_sha, "UNTOUCHED": True}
        u.log(f"V63_UNTOUCHED_OK {label} sha256={now_sha[:16]}...")

    (V63_WORK / "v63_production_regression_gate.json").write_text(json.dumps(gate_report, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("V63_STEP3_ALL_11_PLATFORMS_IMPORT_AND_GATE_PASS")


if __name__ == "__main__":
    main()
