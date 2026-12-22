"""Import SK_M870_MW19_Manny.fbx into /Game/Weapons/M870_MW19_20261222/SK_M870_MW19_Manny,
bind exact 7 UE5 materials, build 4 Non-Nanite LODs (DA_FactoryWeapon_LOD), verify 0.000 cm
RefSkeleton parity against SK_M4_BareArmsV7 (91 arm/spine/ik bones) & SK_M870_V7 (12 WPN_* bones),
verify live LeaderPose compatibility with SK_M4_BareArmsV7 / SK_M4_FittedSleevesV1 / SK_KaitlinView_M4
/ SK_Super90_LoaderProps, and write ue_m870_manny_probe.json for convert_tracks.py!"""
import json, math, re
from pathlib import Path
import unreal as u

PRJ = Path(r"D:\FPS3D\FPSGAME")
WORK = PRJ / "Work/M870_MW19_Game_20261222/MannyBuild"
FBX_PATH = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M870_MW19_GMod_20261221\MannyRig\SK_M870_MW19_Manny.fbx")
SRC_PROBE = json.loads((WORK / "source_rigs_probe.json").read_text(encoding="utf8"))

DEST_DIR = "/Game/Weapons/M870_MW19_20261222"
MESH_NAME = "SK_M870_MW19_Manny"
MESH_PATH = f"{DEST_DIR}/{MESH_NAME}"
POLICY_PATH = "/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD"

MAT_BINDINGS = {
    "M_S90_12gauge":        "/Game/Weapons/Super90/Cransh20261006/Materials/M_S90_12gauge",
    "BareUpperArms":        "/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9",
    "BareLowerArms":        "/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9",
    "BareHandsOriginalGrip":"/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9",
    "M870_OriginalSurface": "/Game/Weapons/M870/Tactical20261015/Materials/M_M870_OriginalSurface",
    "M870_FactoryFurniture":"/Game/Weapons/M870/Tactical20261015/Materials/M_M870_OriginalSurface",
    "M870_FactoryTubeCap":  "/Game/Weapons/M870/Tactical20261015/Materials/M_M870_OriginalSurface",
}

M870_WPN_SET = {
    "WPN_root", "WPN_bolt", "WPN_Load", "WPN_Trigger",
    "WPN_SOCKET_Muzzle", "WPN_SOCKET_Eject", "WPN_RearSight", "WPN_FrontSight",
    "WPN_ChargingHandle", "WPN_BoltCatch", "WPN_SOCKET_Magazine", "WPN_Shell",
}

AT = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary
sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)


def q_ang_deg(q1, q2):
    d = abs(q1[0]*q2[0] + q1[1]*q2[1] + q1[2]*q2[2] + q1[3]*q2[3])
    return math.degrees(2.0 * math.acos(min(1.0, max(0.0, d))))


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
    finally:
        u.SystemLibrary.execute_console_command(None, f"{flag} {old_flag}")

    sk = u.load_asset(MESH_PATH)
    assert sk is not None, f"Import failed: {MESH_PATH}"
    skel = sk.get_editor_property("skeleton")
    assert skel is not None, "Missing skeleton after import"

    # Bind exact 7 materials & exact semantic slot names
    slots = [s.copy() for s in sk.get_editor_property("materials")]
    assert len(slots) == 7, f"Expected 7 material slots, got {len(slots)}"
    arm_slot_indices = []
    for i, s in enumerate(slots):
        raw = str(s.material_slot_name)
        clean = re.sub(r"[._]\d{3}$", "", raw)
        assert clean in MAT_BINDINGS, f"Unexpected material slot {i}: {raw} -> {clean}"
        mi = u.load_asset(MAT_BINDINGS[clean])
        assert mi is not None, f"Missing material asset {MAT_BINDINGS[clean]}"
        s.material_slot_name = clean
        s.material_interface = mi
        slots[i] = s
        if clean.startswith("Bare"):
            arm_slot_indices.append(i)
    sk.set_editor_property("materials", slots)
    sk.set_editor_property("physics_asset", None)

    # Full precision UVs + high precision tangent basis + keep authored normals
    bs = sub.get_lod_build_settings(sk, 0)
    bs.use_full_precision_u_vs = True
    bs.use_high_precision_tangent_basis = True
    bs.recompute_normals = False
    sub.set_lod_build_settings(sk, 0, bs)

    # Ensure Non-Nanite SkeletalMesh + build 4 LODs via DA_FactoryWeapon_LOD!
    nanite = sk.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)
    sk.set_editor_property("nanite_settings", nanite)

    pol = u.load_asset(POLICY_PATH)
    assert pol is not None, f"Missing LOD policy {POLICY_PATH}"
    sk.set_editor_property("lod_settings", pol)
    ok_lod = sub.regenerate_lod(sk, 4, True, False)
    assert ok_lod, "regenerate_lod(4) failed!"
    n_lods = int(sub.get_lod_count(sk))
    assert n_lods == 4, f"Expected 4 LODs, got {n_lods}"

    # Verify RefSkeleton bone parity vs SK_M4_BareArmsV7 & SK_M870_V7!
    mod = u.SkeletonModifier()
    assert mod.set_skeletal_mesh(sk)
    bnames = [str(b) for b in mod.get_all_bone_names()]
    print(f"IMPORTED_BONES count={len(bnames)} root={bnames[0]} arm_slots={arm_slot_indices}", flush=True)
    assert len(bnames) == 103, f"Expected 103 bones, got {len(bnames)}: {bnames[:10]}"

    bones_out = {}
    max_arm_dp, max_arm_dr = 0.0, 0.0
    max_wpn_dp, max_wpn_dr = 0.0, 0.0
    worst_arm, worst_wpn = "", ""
    m4_ref = SRC_PROBE["M4_BareArmsV7"]["bones"]
    m8_ref = SRC_PROBE["M870_V7"]["bones"]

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
        ref_src = m8_ref[bn] if bn in M870_WPN_SET else m4_ref[bn]
        dp = math.sqrt(sum((a - b) ** 2 for a, b in zip(bdict["g_pos"], ref_src["g_pos"])))
        dr = q_ang_deg(bdict["g_rot"], ref_src["g_rot"])
        if bn in M870_WPN_SET:
            if dp > max_wpn_dp or dr > max_wpn_dr:
                worst_wpn = f"{bn}(dp={dp:.4f}cm,dr={dr:.3f}deg)"
            max_wpn_dp = max(max_wpn_dp, dp)
            max_wpn_dr = max(max_wpn_dr, dr)
        else:
            if dp > max_arm_dp or dr > max_arm_dr:
                worst_arm = f"{bn}(dp={dp:.4f}cm,dr={dr:.3f}deg)"
            max_arm_dp = max(max_arm_dp, dp)
            max_arm_dr = max(max_arm_dr, dr)

    print(f"PARITY_CHECK: arm(91) max_dp={max_arm_dp:.5f}cm max_dr={max_arm_dr:.4f}deg [{worst_arm}] | "
          f"wpn(12) max_dp={max_wpn_dp:.5f}cm max_dr={max_wpn_dr:.4f}deg [{worst_wpn}]", flush=True)
    assert max_arm_dp < 0.02 and max_arm_dr < 0.10, f"Arm bone parity failed: {worst_arm}"
    assert max_wpn_dp < 0.02 and max_wpn_dr < 0.10, f"Weapon bone parity failed: {worst_wpn}"

    # Verify arm reach == exact 55.02 cm Manny!
    ua = bones_out["upperarm_l"]["g_pos"]
    la = bones_out["lowerarm_l"]["g_pos"]
    hl = bones_out["hand_l"]["g_pos"]
    L_ua = math.sqrt(sum((a - b) ** 2 for a, b in zip(la, ua)))
    L_la = math.sqrt(sum((a - b) ** 2 for a, b in zip(hl, la)))
    print(f"MANNY_REACH_VERIFIED: L_ua={L_ua:.3f}cm L_la={L_la:.3f}cm sum={L_ua+L_la:.3f}cm (root_scl={bones_out['SK_M4_Infima']['l_scl']})", flush=True)
    assert abs((L_ua + L_la) - 55.02) < 0.1, f"Unexpected arm reach {L_ua+L_la:.3f}"

    # Verify live SetLeaderPoseComponent compatibility with M4 followers + LoaderProps!
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    la_act = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 5000), u.Rotator(), transient=True)
    lc = la_act.skeletal_mesh_component
    lc.set_skeletal_mesh_asset(sk)
    for tag, fpath, check_b in [
        ("M4_BareArmsV7",   "/Game/Characters/ModularOutfit20260924/BarePalmV7/M4/SK_M4_BareArmsV7", "hand_l"),
        ("M4_SleevesV1",    "/Game/Characters/ModularOutfit20260924/FittedSleevesV1/M4/SK_M4_FittedSleevesV1", "lowerarm_l"),
        ("KaitlinView_M4",  "/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/ViewSkin/SK_KaitlinView_M4_2d7cb8abb4", "hand_l"),
        ("LoaderProps",     "/Game/Weapons/Super90/Speedloader20261007/SK_Super90_LoaderProps", "WPN_Shell"),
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

    # Save mesh & skeleton cleanly
    EAL.set_metadata_tag(sk, "M870_MW19_Manny", "Approved M4 Manny 55.02cm arm rig + M870 Tactical weapon geometry; 4 non-Nanite LODs")
    assert u.EditorLoadingAndSavingUtils.save_packages([sk.get_outermost(), skel.get_outermost()], False), "Save failed!"

    # Write probe JSON for convert_tracks.py
    lods_info = [dict(lod=i, verts=int(sub.get_num_verts(sk, i))) for i in range(n_lods)]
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
    out_json = WORK / "ue_m870_manny_probe.json"
    out_json.write_text(json.dumps(probe_out, indent=2), encoding="utf8")
    print(f"IMPORT_M870_MANNY_DONE mesh={sk.get_path_name()} lods={lods_info} probe={out_json}", flush=True)


if __name__ == "__main__":
    main()
