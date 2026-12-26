r"""Losslessly import all 4 dual-preserved shared assets (V4 Iron Sights + UGR-2 Trigger Guards)
into UE 5.8 and enforce BOTH Legendary Iron Sight AND UGR-2 hard regression gates."""
import array, json
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Work\LegendaryIronSightAudit_20261225\Merged4")

E      = u.EditorAssetLibrary
AT     = u.AssetToolsHelpers.get_asset_tools()
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
AU     = u.GeometryScript_AssetUtils
ED     = u.GeometryScript_MeshEdits
NRM    = u.GeometryScript_Normals
UVS    = u.GeometryScript_UVs
MATS   = u.GeometryScript_Materials
LU     = u.GeometryScript_List
ACTOR_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)

def pick(r, cls):
    if isinstance(r, tuple):
        for x in r:
            if isinstance(x, cls): return x
    return r

def ids(fn, *args):
    return list(LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList)))

def import_static_bin_with_sockets(bin_path: Path, ue_path: str, slot_mats: list, sockets: list):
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
    assert sm is not None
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
        u.StaticMeshReductionSettings(percent_triangles=0.35, screen_size=0.35),
        u.StaticMeshReductionSettings(percent_triangles=0.14, screen_size=0.14),
        u.StaticMeshReductionSettings(percent_triangles=0.05, screen_size=0.05),
    ]
    SM_SUB.set_lods_with_notification(sm, u.StaticMeshReductionOptions(reduction_settings=lods, auto_compute_lod_screen_size=False), apply_changes=True)
    for i, (_, m) in enumerate(slot_mats):
        if i < len(sm.static_materials): sm.set_material(i, m)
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
    E.save_loaded_asset(sm, False)
    u.log(f"DUAL_MERGED_STATIC_OK {ue_path} tris={sm.get_num_triangles(0)} lods={sm.get_num_lods()} mats={[str(m.material_slot_name) for m in sm.static_materials]} socks={[s[0] for s in sockets]}")

def import_merged_sk(fbx_path: Path, ue_path: str, skel_path: str, slot_specs: list, exp_morphs: int, exp_bones: int):
    orig_sk = u.load_asset(ue_path)
    orig_lod  = orig_sk.get_editor_property("lod_settings") if orig_sk else None
    orig_phys = orig_sk.get_editor_property("physics_asset") if orig_sk else None
    orig_pp   = orig_sk.get_editor_property("post_process_anim_blueprint") if orig_sk else None
    dest_dir, dest_name = ue_path.rsplit("/", 1)
    skel = u.load_asset(skel_path)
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
    task.set_editor_property("filename", str(fbx_path))
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("replace_existing", True); task.set_editor_property("automated", True)
    task.set_editor_property("save", False); task.set_editor_property("options", opts)
    AT.import_asset_tasks([task])

    sk = u.load_asset(ue_path)
    if orig_lod is not None:  sk.set_editor_property("lod_settings", orig_lod)
    if orig_phys is not None: sk.set_editor_property("physics_asset", orig_phys)
    if orig_pp is not None:   sk.set_editor_property("post_process_anim_blueprint", orig_pp)
    ms = list(sk.materials)
    assert len(ms) == len(slot_specs), f"Slot count mismatch on {ue_path}: got {len(ms)} expected {len(slot_specs)}"
    for i, (sn, mpath) in enumerate(slot_specs):
        mi = u.load_asset(mpath)
        assert mi is not None, f"Null mat {mpath} for {sn} on {ue_path}"
        ms[i].material_slot_name = u.Name(sn)
        ms[i].material_interface = mi
    sk.materials = ms
    E.save_loaded_asset(sk, False)

    got_m = len(sk.get_all_morph_target_names())
    act = ACTOR_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0,0,0), u.Rotator(0,0,0))
    c = act.skeletal_mesh_component; c.set_skeletal_mesh_asset(sk); got_b = c.get_num_bones()
    ACTOR_SUB.destroy_actor(act)
    assert got_m == exp_morphs and got_b == exp_bones, f"Gate fail {ue_path}: m={got_m}/{exp_morphs} b={got_b}/{exp_bones}"
    u.log(f"DUAL_MERGED_SK_OK {ue_path} morphs={got_m}/{exp_morphs} bones={got_b}/{exp_bones} slots={[(i, str(m.material_slot_name), m.material_interface.get_name()) for i,m in enumerate(sk.materials)]}")

# 1. SK_AKM_BlackFalcon_FactoryIrons (76/76 morphs, 101 bones, [4,5]=BareSkinV9, [6]=M_UGR2_TriggerGuard, V4 Clean Rail!)
import_merged_sk(
    OUT_DIR / "akm_aegis_v4_ugr2_merged.fbx",
    "/Game/Weapons/AKMBlackFalcon/R2/SK_AKM_BlackFalcon_FactoryIrons",
    "/Game/Weapons/M4HK416Replica/SK_M4_HK416_Skeleton",
    [
        ("M_AKM_Soviet_Magazine", "/Game/Weapons/AKMIntegration/SurfaceStandard20261001/Materials/MI_AKM_R01_magazine_be97ccbfab"),
        ("M_AKM_Soviet_PBR",      "/Game/Weapons/AKMIntegration/SurfaceStandard20261001/Materials/MI_AKM_R01_receiver_0430bc0fce"),
        ("M_AKM_FactoryStock",    "/Game/Weapons/AKMIntegration/SurfaceStandard20261001/Materials/MI_AKM_R01_furniture_metal_1b41e59013"),
        ("M_AKM_FactoryRearGrip", "/Game/Weapons/AKMIntegration/SurfaceStandard20261001/Materials/MI_AKM_R01_furniture_metal_1b41e59013"),
        ("MI_Manny_01",           "/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9"),
        ("MI_Manny_02",           "/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9"),
        ("M_UGR2_TriggerGuard",   "/Game/Weapons/RearGripUGR2/Materials/MI_UGR2_AKM_ForgedSteel"),
    ],
    exp_morphs=76, exp_bones=101,
)

# 2. SK_M16_DawnVerdict_Manny (72/72 morphs, 108 bones, [8,9]=BareSkinV9, [10]=MI_LegIron_M16Dawn, [11]=M_UGR2_TriggerGuard!)
import_merged_sk(
    OUT_DIR / "m16a2_dawn_v4_ugr2_merged.fbx",
    "/Game/Weapons/M16A2/DawnVerdict_20261214/SK_M16_DawnVerdict_Manny",
    "/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny_Skeleton",
    [
        ("M_M16_Magazine",       "/Game/Weapons/M16A2/SurfaceStandard20261001/Materials/MI_M16_R01_magazine_238951d442"),
        ("M_M16_Flash_Hider",    "/Game/Weapons/M16A2/SurfaceStandard20261001/Materials/MI_M16_R01_muzzle_6b2d909707"),
        ("M_M16_PistolGrip",     "/Game/Weapons/M16A2/SurfaceStandard20261001/Materials/MI_M16_R01_furniture_f0f74d5107"),
        ("M_M16_Stock",          "/Game/Weapons/M16A2/SurfaceStandard20261001/Materials/MI_M16_R01_furniture_f0f74d5107"),
        ("MI_M16Dawn_Body",      "/Game/Weapons/M16A2/DawnVerdict_20261214/Materials/MI_M16Dawn_Body"),
        ("MI_M16Dawn_Handguard", "/Game/Weapons/M16A2/DawnVerdict_20261214/Materials/MI_M16Dawn_Handguard"),
        ("M_M16Dawn_Crystal",    "/Game/Weapons/M16A2/DawnVerdict_20261214/Materials/M_M16Dawn_Crystal"),
        ("M_M16Dawn_Emissive",   "/Game/Weapons/M16A2/DawnVerdict_20261214/Materials/M_M16Dawn_Emissive"),
        ("MI_Manny_01",          "/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9"),
        ("MI_Manny_02",          "/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9"),
        ("MI_LegIron_M16Dawn",   "/Game/Weapons/LegendaryIronSights_20261225/Materials/MI_LegIron_M16Dawn"),
        ("M_UGR2_TriggerGuard",  "/Game/Weapons/RearGripUGR2/Materials/MI_UGR2_M16_DawnVerdict"),
    ],
    exp_morphs=72, exp_bones=108,
)

# 3 & 4. SM_AKM_RedRidge_Exterior & OpticClear (V4/V5 Sights + UGR-2 Guard + 4 sockets + 4 LODs!)
m_fl_body = u.load_asset("/Game/Weapons/AKMIronSturgeon/R25/Materials/M_FL_R25_EmberBody")
m_fl_cnc  = u.load_asset("/Game/Weapons/AKMIronSturgeon/R25/Materials/M_FL_R25_CNCHardware")
m_fl_iron = u.load_asset("/Game/Weapons/LegendaryIronSights_20261225/Materials/MI_LegIron_AKMFireLance")
m_fl_ugr  = u.load_asset("/Game/Weapons/RearGripUGR2/Materials/MI_UGR2_AKM_FireLance")
fl_sockets = [
    ("RR_VisualMuzzleSeat", u.Vector(0.08, 59.4000, 4.2600)),
    ("RR_VisualOpticSeat",  u.Vector(0.08,  9.2500, 9.6500)),
    ("RR_VisualLowerRail",  u.Vector(0.08, 28.5000, 0.7600)),
    ("RR_VisualCoreRotor",  u.Vector(0.08,  2.3500, 4.9500)),
]
fl_4slots = [
    ("M_FL_R25_EmberBody",      m_fl_body),
    ("M_FL_R25_CNCHardware",    m_fl_cnc),
    ("MI_LegIron_AKMFireLance", m_fl_iron),
    ("M_UGR2_TriggerGuard",     m_fl_ugr),
]
import_static_bin_with_sockets(
    OUT_DIR / "SM_AKM_RedRidge_Exterior_V5_UGR2.bin",
    "/Game/Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior",
    fl_4slots, fl_sockets,
)
import_static_bin_with_sockets(
    OUT_DIR / "SM_AKM_RedRidge_OpticClear_V5_UGR2.bin",
    "/Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_OpticClear",
    fl_4slots, fl_sockets,
)
u.log("SYNC_4_SHARED_UE5_ALL_PASS")
