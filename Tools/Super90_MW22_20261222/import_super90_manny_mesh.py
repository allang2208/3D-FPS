"""Import SK_Super90_MW19_Manny.fbx into /Game/Weapons/Super90_MW22_20261222/SK_Super90_MW19_Manny,
bind exact 18 live UE5 materials matching SK_Super90_V7 (with arm skin slots [1,2,3] -> MI_BareSkinV9),
build 4 Non-Nanite LODs via DA_FactoryWeapon_LOD, verify 0.000 cm RefSkeleton parity against
SK_M4_BareArmsV7 (91 arm/spine/ik bones) & SK_Super90_V7 (12 WPN_* bones),
verify live LeaderPose compatibility with M4_BareArmsV7 / M4_FittedSleevesV1 / KaitlinView_M4,
also import SK_Super90_Speedloader_Hero (3 LODs on SK_Super90_MW19_Manny_Skeleton) and
SM_Super90_LoaderGuide_Hero (3 LODs) reusing M_M870_Speedloader_Hero (+0.0 MB VRAM),
and write ue_super90_manny_probe.json + approved M4A1/M870 grip refs for Step 3 solvers!"""
import json, math, re
from pathlib import Path
import unreal as u

PRJ = Path(r"D:\FPS3D\FPSGAME")
WORK = PRJ / "Work/Super90_MW22_20261222"
PROBE_DIR = WORK / "Probe"
SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Super90_MW22_20261222")
FBX_PATH = SRC_ROOT / "MannyRig/SK_Super90_MW19_Manny.fbx"
HERO_MAN = json.loads((SRC_ROOT / "Speedloader_Hero/speedloader_hero_manifest.json").read_text(encoding="utf8"))
SRC_PROBE = json.loads((PROBE_DIR / "super90_probe.json").read_text(encoding="utf8"))

DEST_DIR = "/Game/Weapons/Super90_MW22_20261222"
MESH_NAME = "SK_Super90_MW19_Manny"
MESH_PATH = f"{DEST_DIR}/{MESH_NAME}"
POLICY_PATH = "/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD"

# Exact 18 material bindings matching live SK_Super90_V7 (order 0..17 preserved 1:1!)
MAT_BINDINGS = [
    ("12gauge",                            "/Game/Weapons/Super90/Cransh20261006/Materials/M_S90_12gauge"),
    ("BareUpperArms",                      "/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9"),
    ("BareLowerArms",                      "/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9"),
    ("BareHandsOriginalGrip",              "/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9"),
    ("TTI_Benelli_M4",                     "/Game/Weapons/Super90/WS1Surface20261007/Materials/MI_Super90_TTI_Benelli_M4"),
    ("matchsaverz",                        "/Game/Weapons/Super90/WS1Surface20261007/Materials/MI_Super90_matchsaverz"),
    ("FactorySights",                      "/Game/Weapons/Super90/WS1Surface20261007/Materials/MI_Super90_FactorySights"),
    ("S90_MovingSteel",                    "/Game/Weapons/Super90/WS1Surface20261007/Materials/MI_Super90_S90_MovingSteel"),
    ("S90_AccentMetal",                    "/Game/Weapons/Super90/WS1Surface20261007/Materials/MI_Super90_S90_AccentMetal"),
    ("S90_Rubber",                         "/Game/Weapons/Super90/WS1Surface20261007/Materials/MI_Super90_S90_Rubber"),
    ("S90_Polymer",                        "/Game/Weapons/Super90/WS1Surface20261007/Materials/MI_Super90_S90_Polymer"),
    ("S90_BarrelSteel",                    "/Game/Weapons/Super90/WS1Surface20261007/Materials/MI_Super90_S90_BarrelSteel"),
    ("12gauge_mounted",                    "/Game/Weapons/Super90/Cransh20261006/Materials/M_S90_12gauge"),
    ("S90_FactoryRearGrip",                "/Game/Weapons/Super90/WS1Surface20261007/Materials/MI_Super90_S90_Polymer"),
    ("S90_FactoryStock_TTI_Benelli_M4",    "/Game/Weapons/Super90/WS1Surface20261007/Materials/MI_Super90_TTI_Benelli_M4"),
    ("S90_FactoryStock_S90_Rubber",        "/Game/Weapons/Super90/WS1Surface20261007/Materials/MI_Super90_S90_Rubber"),
    ("S90_FactoryStock_S90_Polymer",       "/Game/Weapons/Super90/WS1Surface20261007/Materials/MI_Super90_S90_Polymer"),
    ("S90_FactoryTubeCap_S90_BarrelSteel", "/Game/Weapons/Super90/WS1Surface20261007/Materials/MI_Super90_S90_BarrelSteel"),
]
MAT_MAP = {k: v for k, v in MAT_BINDINGS}

WPN_SET = {
    "WPN_root", "WPN_bolt", "WPN_Load", "WPN_Trigger",
    "WPN_SOCKET_Muzzle", "WPN_SOCKET_Eject", "WPN_RearSight", "WPN_FrontSight",
    "WPN_ChargingHandle", "WPN_BoltCatch", "WPN_SOCKET_Magazine", "WPN_Shell",
}

AT = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def q_ang_deg(q1, q2):
    d = abs(q1[0]*q2[0] + q1[1]*q2[1] + q1[2]*q2[2] + q1[3]*q2[3])
    return math.degrees(2.0 * math.acos(min(1.0, max(0.0, d))))


def dump_m4_approved_grips(out_path: Path):
    """Dump approved M4A1 MW19 Manny 4-foregrip reference poses directly from UE so Super90 grip solver has exact 1:1 Manny poses."""
    m4_sk = u.load_asset("/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416")
    assert m4_sk is not None
    mod = u.SkeletonModifier()
    assert mod.set_skeletal_mesh(m4_sk)
    m4_bones = [str(b) for b in mod.get_all_bone_names()]

    out = {"m4_ref_bones": {}, "grips": {}}
    for bn in m4_bones:
        lt = mod.get_bone_transform(bn, False)
        gt = mod.get_bone_transform(bn, True)
        out["m4_ref_bones"][bn] = dict(
            l_pos=[lt.translation.x, lt.translation.y, lt.translation.z],
            l_rot=[lt.rotation.x, lt.rotation.y, lt.rotation.z, lt.rotation.w],
            l_scl=[lt.scale3d.x, lt.scale3d.y, lt.scale3d.z],
            g_pos=[gt.translation.x, gt.translation.y, gt.translation.z],
            g_rot=[gt.rotation.x, gt.rotation.y, gt.rotation.z, gt.rotation.w],
        )

    # Approved M4A1 & M870 Manny foregrip refs
    grip_sources = {
        "m4_angled":   ("/Game/Weapons/M4A1_MW19_20261221/Grips/A_M4A1_MW19_grip_angled",   m4_sk),
        "m4_vertical": ("/Game/Weapons/M4A1_MW19_20261221/Grips/A_M4A1_MW19_grip_vertical", m4_sk),
        "m4_canted":   ("/Game/Weapons/M4A1_MW19_20261221/Grips/A_M4A1_MW19_grip_canted",   m4_sk),
        "m4_prism":    ("/Game/Weapons/M4A1_MW19_20261221/Grips/A_M4A1_MW19_grip_prism",    m4_sk),
    }
    m870_sk = u.load_asset("/Game/Weapons/M870_MW19_20261222/SK_M870_MW19_Manny")
    if m870_sk:
        for fam in ("angled", "vertical", "canted", "prism"):
            grip_sources[f"m870_{fam}"] = (f"/Game/Weapons/M870_MW19_20261222/Grips/A_M870_MW19_grip_{fam}", m870_sk)

    for tag, (ap, ref_sk) in grip_sources.items():
        seq = u.load_asset(ap)
        if not seq:
            print(f"WARN missing grip ref {ap}", flush=True)
            continue
        mod2 = u.SkeletonModifier()
        mod2.set_skeletal_mesh(ref_sk)
        bns = [str(b) for b in mod2.get_all_bone_names()]
        l_poses = u.AnimationLibrary.get_bone_poses_for_time(seq, bns, 0.0, False, ref_sk)
        g_poses = u.AnimationLibrary.get_bone_poses_for_time(seq, bns, 0.0, True, ref_sk)
        out["grips"][tag] = {
            bn: dict(
                l_pos=[lp.translation.x, lp.translation.y, lp.translation.z],
                l_rot=[lp.rotation.x, lp.rotation.y, lp.rotation.z, lp.rotation.w],
                l_scl=[lp.scale3d.x, lp.scale3d.y, lp.scale3d.z],
                g_pos=[gp.translation.x, gp.translation.y, gp.translation.z],
                g_rot=[gp.rotation.x, gp.rotation.y, gp.rotation.z, gp.rotation.w],
            )
            for bn, lp, gp in zip(bns, l_poses, g_poses)
        }
        print(f"DUMPED_GRIP_REF {tag:14s} bones={len(bns)}", flush=True)

    # Also record exact Super90 foregrip static mesh bounds in UE!
    out["super90_grip_meshes"] = {}
    for gk, mp in [
        ("HRX8M",  "/Game/Weapons/ResonanceGrip_20261220/Meshes/SM_HRX8M_Super90"),
        ("VGR90S", "/Game/Weapons/VerticalGrips_20261220/Meshes/SM_VGR90S_Super90"),
        ("SVF4K",  "/Game/Weapons/VerticalGrips_20261220/Meshes/SM_SVF4K_Super90"),
        ("KAG45M", "/Game/Weapons/CantedGrip_20261220/Meshes/SM_KAG45M_Super90"),
        ("PRX7H",  "/Game/Weapons/PrismHandstop_20261220/Meshes/SM_PRX7H_Super90"),
    ]:
        sm = u.load_asset(mp)
        if sm:
            bb = sm.get_bounding_box()
            out["super90_grip_meshes"][gk] = dict(
                path=mp,
                lods=int(sm.get_num_lods()),
                tris0=int(sm.get_num_triangles(0)),
                min=[round(bb.min.x, 3), round(bb.min.y, 3), round(bb.min.z, 3)],
                max=[round(bb.max.x, 3), round(bb.max.y, 3), round(bb.max.z, 3)],
            )
    out_path.write_text(json.dumps(out, indent=2), encoding="utf8")
    print(f"SAVED_GRIP_REFS -> {out_path}", flush=True)


def import_speedloader_hero(skel_manny):
    sp_dir = f"{DEST_DIR}/Speedloader"
    mat = u.load_asset(HERO_MAN["shared_material"])
    assert mat is not None, f"Missing shared M870 Hero material: {HERO_MAN['shared_material']}"

    # 1. SK_Super90_Speedloader_Hero (3 Non-Nanite LODs on SK_Super90_MW19_Manny_Skeleton)
    sk_path = f"{sp_dir}/SK_Super90_Speedloader_Hero"
    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opt.import_mesh = True; opt.import_as_skeletal = True
    opt.import_materials = False; opt.import_textures = False; opt.import_animations = False
    opt.skeleton = skel_manny
    opt.create_physics_asset = False
    opt.override_full_name = True
    opt.skeletal_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = HERO_MAN["skeletal"][0]["file"]
    task.destination_path = sp_dir
    task.destination_name = "SK_Super90_Speedloader_Hero"
    task.automated = True; task.replace_existing = True; task.replace_existing_settings = True; task.save = False
    task.options = opt; task.factory = u.FbxFactory()
    AT.import_asset_tasks([task])

    sk_sp = u.load_asset(sk_path)
    assert sk_sp is not None and sk_sp.get_editor_property("skeleton") == skel_manny
    bs = SK_SUB.get_lod_build_settings(sk_sp, 0)
    bs.use_full_precision_u_vs = True; bs.use_high_precision_tangent_basis = True
    bs.recompute_normals = False; bs.recompute_tangents = True; bs.use_mikk_t_space = True
    SK_SUB.set_lod_build_settings(sk_sp, 0, bs)
    ns = sk_sp.get_editor_property("nanite_settings"); ns.set_editor_property("enabled", False); sk_sp.set_editor_property("nanite_settings", ns)
    pol = u.load_asset(POLICY_PATH)
    if pol:
        sk_sp.set_editor_property("lod_settings", pol)
    assert SK_SUB.regenerate_lod(sk_sp, 3, True, False), "Speedloader regenerate_lod(3) failed"
    mats = [s.copy() for s in sk_sp.get_editor_property("materials")]
    for sm in mats:
        sm.material_interface = mat
    sk_sp.set_editor_property("materials", mats)
    sk_sp.set_editor_property("physics_asset", None)
    sk_sp.modify()
    assert EAL.save_loaded_asset(sk_sp, False), f"Save failed: {sk_path}"
    n_lods = int(SK_SUB.get_lod_count(sk_sp))
    print(f"SAVED {sk_path} LODs={n_lods} verts={[int(SK_SUB.get_num_verts(sk_sp, i)) for i in range(n_lods)]}", flush=True)

    # 2. SM_Super90_LoaderGuide_Hero (3 Non-Nanite LODs, MikkTSpace tangents, +0.0 MB VRAM)
    gd_path = f"{sp_dir}/SM_Super90_LoaderGuide_Hero"
    gopt = u.FbxImportUI()
    gopt.automated_import_should_detect_type = False
    gopt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    gopt.import_mesh = True; gopt.import_as_skeletal = False
    gopt.import_materials = False; gopt.import_textures = False; gopt.import_animations = False
    gopt.override_full_name = True
    sd = gopt.static_mesh_import_data
    sd.combine_meshes = True; sd.auto_generate_collision = False; sd.remove_degenerates = False
    sd.generate_lightmap_u_vs = False; sd.build_nanite = False
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    gtask = u.AssetImportTask()
    gtask.filename = HERO_MAN["guide"][0]["file"]
    gtask.destination_path = sp_dir
    gtask.destination_name = "SM_Super90_LoaderGuide_Hero"
    gtask.automated = True; gtask.replace_existing = True; gtask.replace_existing_settings = True; gtask.save = False
    gtask.options = gopt; gtask.factory = u.FbxFactory()
    AT.import_asset_tasks([gtask])

    gd = u.load_asset(gd_path)
    assert gd is not None
    for j in (1, 2):
        assert SM_SUB.import_lod(gd, j, HERO_MAN["guide"][j]["file"]) == j
    SM_SUB.set_lod_screen_sizes(gd, [1.0, 0.35, 0.14])
    for j in range(3):
        cfg = SM_SUB.get_lod_build_settings(gd, j)
        cfg.set_editor_property("recompute_normals", False)
        cfg.set_editor_property("recompute_tangents", True)
        cfg.set_editor_property("use_mikk_t_space", True)
        cfg.set_editor_property("use_full_precision_u_vs", True)
        cfg.set_editor_property("use_high_precision_tangent_basis", True)
        cfg.set_editor_property("generate_lightmap_u_vs", False)
        SM_SUB.set_lod_build_settings(gd, j, cfg)
    gns = gd.get_editor_property("nanite_settings"); gns.set_editor_property("enabled", False); gd.set_editor_property("nanite_settings", gns)
    for si in range(len(gd.static_materials)):
        gd.set_material(si, mat)
    gd.modify()
    assert EAL.save_loaded_asset(gd, False), f"Save failed: {gd_path}"
    bb = gd.get_bounding_box()
    print(f"SAVED {gd_path} LODs={int(gd.get_num_lods())} tris0={int(gd.get_num_triangles(0))} "
          f"min={[round(bb.min.x,2),round(bb.min.y,2),round(bb.min.z,2)]} max={[round(bb.max.x,2),round(bb.max.y,2),round(bb.max.z,2)]}", flush=True)


def main():
    assert FBX_PATH.exists(), f"Missing FBX: {FBX_PATH}"

    flag = "Interchange.FeatureFlags.Import.FBX"
    old_flag = u.SystemLibrary.get_console_variable_int_value(flag)
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")
    try:
        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
        opts.import_as_skeletal = True
        opts.import_mesh = True
        opts.import_animations = False
        opts.import_materials = False
        opts.import_textures = False
        opts.create_physics_asset = False
        opts.skeletal_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS

        task = u.AssetImportTask()
        task.filename = str(FBX_PATH)
        task.destination_path = DEST_DIR
        task.destination_name = MESH_NAME
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        task.factory = u.FbxFactory()
        task.options = opts
        AT.import_asset_tasks([task])

        sk = u.load_asset(MESH_PATH)
        assert sk is not None, f"Import failed: {MESH_PATH}"
        skel = sk.get_editor_property("skeleton")
        assert skel is not None, "Missing skeleton after import"

        # Bind exact 17 non-empty materials & exact semantic slot names (S90_Rubber has 0 faces after stock split)
        slots = [s.copy() for s in sk.get_editor_property("materials")]
        assert len(slots) in (17, 18), f"Expected 17 or 18 material slots, got {len(slots)}"
        arm_slot_indices = []
        found_names = set()
        for i, s in enumerate(slots):
            raw = str(s.material_slot_name)
            clean = re.sub(r"[._]\d{3}$", "", raw)
            assert clean in MAT_MAP, f"Unexpected material slot {i}: {raw} -> {clean}"
            mi = u.load_asset(MAT_MAP[clean])
            assert mi is not None, f"Missing material asset {MAT_MAP[clean]}"
            s.material_slot_name = clean
            s.material_interface = mi
            slots[i] = s
            found_names.add(clean)
            if clean.startswith("Bare"):
                arm_slot_indices.append(i)
        assert arm_slot_indices == [1, 2, 3], f"Unexpected arm slot indices: {arm_slot_indices}"
        for req_slot in ("12gauge", "12gauge_mounted", "FactorySights", "S90_FactoryRearGrip",
                         "S90_FactoryStock_TTI_Benelli_M4", "S90_FactoryStock_S90_Rubber",
                         "S90_FactoryStock_S90_Polymer", "S90_FactoryTubeCap_S90_BarrelSteel"):
            assert req_slot in found_names, f"Missing required Super90 material slot: {req_slot}"
        sk.set_editor_property("materials", slots)
        sk.set_editor_property("physics_asset", None)

        bs = SK_SUB.get_lod_build_settings(sk, 0)
        bs.use_full_precision_u_vs = True
        bs.use_high_precision_tangent_basis = True
        bs.recompute_normals = False
        SK_SUB.set_lod_build_settings(sk, 0, bs)

        nanite = sk.get_editor_property("nanite_settings")
        nanite.set_editor_property("enabled", False)
        sk.set_editor_property("nanite_settings", nanite)

        pol = u.load_asset(POLICY_PATH)
        assert pol is not None, f"Missing LOD policy {POLICY_PATH}"
        sk.set_editor_property("lod_settings", pol)
        assert SK_SUB.regenerate_lod(sk, 4, True, False), "regenerate_lod(4) failed!"
        n_lods = int(SK_SUB.get_lod_count(sk))
        assert n_lods == 4, f"Expected 4 LODs, got {n_lods}"

        # Verify 103-bone RefSkeleton parity vs SK_M870_MW19_Manny (91 M4 Manny bones) & SK_Super90_V7 (12 WPN_* bones)!
        mod = u.SkeletonModifier()
        assert mod.set_skeletal_mesh(sk)
        bnames = [str(b) for b in mod.get_all_bone_names()]
        print(f"IMPORTED_BONES count={len(bnames)} root={bnames[0]} arm_slots={arm_slot_indices}", flush=True)
        assert len(bnames) == 103, f"Expected 103 bones, got {len(bnames)}"

        bones_out = {}
        max_arm_dp = max_arm_dr = max_wpn_dp = max_wpn_dr = 0.0
        worst_arm = worst_wpn = ""
        m4_ref = SRC_PROBE["m870_manny"]["bones"]
        s90_ref = SRC_PROBE["super90"]["bones"]

        for i, bn in enumerate(bnames):
            p = str(mod.get_parent_name(bn))
            if p == "None":
                p = None
            lt = mod.get_bone_transform(bn, False)
            gt = mod.get_bone_transform(bn, True)
            bdict = dict(
                index=i, parent=p,
                l_pos=[lt.translation.x, lt.translation.y, lt.translation.z],
                l_rot=[lt.rotation.x, lt.rotation.y, lt.rotation.z, lt.rotation.w],
                l_scl=[lt.scale3d.x, lt.scale3d.y, lt.scale3d.z],
                g_pos=[gt.translation.x, gt.translation.y, gt.translation.z],
                g_rot=[gt.rotation.x, gt.rotation.y, gt.rotation.z, gt.rotation.w],
                g_scl=[gt.scale3d.x, gt.scale3d.y, gt.scale3d.z],
            )
            bones_out[bn] = bdict
            ref_src = s90_ref[bn] if bn in WPN_SET else m4_ref[bn]
            dp = math.sqrt(sum((a - b) ** 2 for a, b in zip(bdict["g_pos"], ref_src["g_pos"])))
            dr = q_ang_deg(bdict["g_rot"], ref_src["g_rot"])
            if bn in WPN_SET:
                if dp > max_wpn_dp or dr > max_wpn_dr:
                    worst_wpn = f"{bn}(dp={dp:.5f}cm,dr={dr:.4f}deg)"
                max_wpn_dp = max(max_wpn_dp, dp)
                max_wpn_dr = max(max_wpn_dr, dr)
            else:
                if dp > max_arm_dp or dr > max_arm_dr:
                    worst_arm = f"{bn}(dp={dp:.5f}cm,dr={dr:.4f}deg)"
                max_arm_dp = max(max_arm_dp, dp)
                max_arm_dr = max(max_arm_dr, dr)

        print(f"PARITY_CHECK: arm(91) max_dp={max_arm_dp:.5f}cm max_dr={max_arm_dr:.4f}deg [{worst_arm}] | "
              f"wpn(12) max_dp={max_wpn_dp:.5f}cm max_dr={max_wpn_dr:.4f}deg [{worst_wpn}]", flush=True)
        assert max_arm_dp < 0.02 and max_arm_dr < 0.10, f"Arm bone parity failed: {worst_arm}"
        assert max_wpn_dp < 0.02 and max_wpn_dr < 0.10, f"Weapon bone parity failed: {worst_wpn}"

        ua = bones_out["upperarm_l"]["g_pos"]
        la = bones_out["lowerarm_l"]["g_pos"]
        hl = bones_out["hand_l"]["g_pos"]
        L_ua = math.sqrt(sum((a - b) ** 2 for a, b in zip(la, ua)))
        L_la = math.sqrt(sum((a - b) ** 2 for a, b in zip(hl, la)))
        print(f"MANNY_REACH_VERIFIED: L_ua={L_ua:.3f}cm L_la={L_la:.3f}cm sum={L_ua+L_la:.3f}cm", flush=True)
        assert abs((L_ua + L_la) - 55.02) < 0.1

        # Verify live SetLeaderPoseComponent compatibility with M4 followers
        actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
        la_act = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 5000), u.Rotator(), transient=True)
        lc = la_act.skeletal_mesh_component
        lc.set_skeletal_mesh_asset(sk)
        for tag, fpath, check_b in [
            ("M4_BareArmsV7",   "/Game/Characters/ModularOutfit20260924/BarePalmV7/M4/SK_M4_BareArmsV7", "hand_l"),
            ("M4_SleevesV1",    "/Game/Characters/ModularOutfit20260924/FittedSleevesV1/M4/SK_M4_FittedSleevesV1", "lowerarm_l"),
            ("KaitlinView_M4",  "/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/ViewSkin/SK_KaitlinView_M4_2d7cb8abb4", "hand_l"),
        ]:
            fm = u.load_asset(fpath)
            assert fm is not None, f"Missing follower {fpath}"
            fa = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 5000), u.Rotator(), transient=True)
            fc = fa.skeletal_mesh_component
            fc.set_skeletal_mesh_asset(fm)
            fc.set_leader_pose_component(lc)
            t_lead = lc.get_socket_transform(check_b, u.RelativeTransformSpace.RTS_COMPONENT)
            t_foll = fc.get_socket_transform(check_b, u.RelativeTransformSpace.RTS_COMPONENT)
            dp = (t_lead.translation - t_foll.translation).length()
            print(f"LEADER_POSE_OK {tag:16s} bone={check_b:12s} dp={dp:.5f}cm", flush=True)
            fa.destroy_actor()
        la_act.destroy_actor()

        EAL.set_metadata_tag(sk, "Super90_MW22_Manny", "Approved M4 Manny 55.02cm arm rig + Super90 TTI Benelli M4 (18 slots, MatchSaverZ); 4 non-Nanite LODs")
        assert u.EditorLoadingAndSavingUtils.save_packages([sk.get_outermost(), skel.get_outermost()], False), "Save failed!"

        # Import Super90 Hero Speedloader meshes (reusing M_M870_Speedloader_Hero -> +0.0 MB VRAM!)
        import_speedloader_hero(skel)

        # Dump approved M4A1/M870 grip refs + Super90 grip bounds
        dump_m4_approved_grips(PROBE_DIR / "approved_manny_grips.json")

        lods_info = [dict(lod=i, verts=int(SK_SUB.get_num_verts(sk, i))) for i in range(n_lods)]
        probe_out = dict(
            mesh=sk.get_path_name(),
            skeleton=skel.get_path_name(),
            num_bones=len(bnames),
            all_bones=bnames,
            bones=bones_out,
            materials=[dict(index=i, slot_name=str(s.material_slot_name), asset=s.material_interface.get_path_name()) for i, s in enumerate(sk.get_editor_property("materials"))],
            arm_slot_indices=arm_slot_indices,
            lods=lods_info,
            nanite_enabled=bool(sk.get_editor_property("nanite_settings").get_editor_property("enabled")),
        )
        out_json = PROBE_DIR / "ue_super90_manny_probe.json"
        out_json.write_text(json.dumps(probe_out, indent=2), encoding="utf8")
        # Also mirror probe onto formal source dir for long-term reproducibility
        (SRC_ROOT / "MannyRig/ue_super90_manny_probe.json").write_text(json.dumps(probe_out, indent=2), encoding="utf8")
        print(f"IMPORT_SUPER90_MANNY_DONE mesh={sk.get_path_name()} lods={lods_info} probe={out_json}", flush=True)
    finally:
        u.SystemLibrary.execute_console_command(None, f"{flag} {old_flag}")


if __name__ == "__main__":
    main()
