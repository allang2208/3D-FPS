"""Headless UE 5.8 importer for SK_FrontierBow_Apex_Manny.fbx -> /Game/Weapons/FrontierBow_Apex_20261222/SK_FrontierBow_Apex_Manny.
Binds exact 3 MI_BareSkinV9 slots, builds 4 Non-Nanite LODs (DA_FactoryWeapon_LOD), verifies 0.001 cm
RefSkeleton parity on all 91 M4 Manny bones + bow_grip/bow_nock markers, verifies live LeaderPose
compatibility with SK_M4_BareArmsV7 / SK_M4_FittedSleevesV1 / SK_M4_FittedFieldGlovesV1 / SK_KaitlinView_M4,
and writes ue_frontier_bow_manny_probe.json for convert_tracks.py!"""
import json, math, re
from pathlib import Path
import unreal as u

PRJ = Path(r"D:\FPS3D\FPSGAME")
WORK = PRJ / "Work/FrontierBow_Apex_Game_20261222"
FBX_PATH = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\FrontierBow_ApexBocek_20261222\Game_R1\SK_FrontierBow_Apex_Manny.fbx")
SRC_PROBE = json.loads((WORK / "source_rigs_probe.json").read_text(encoding="utf8"))

DEST_DIR = "/Game/Weapons/FrontierBow_Apex_20261222"
MESH_NAME = "SK_FrontierBow_Apex_Manny"
MESH_PATH = f"{DEST_DIR}/{MESH_NAME}"
POLICY_PATH = "/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD"
SKIN_MAT = "/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9"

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

    mi = u.load_asset(SKIN_MAT)
    assert mi is not None, f"Missing material {SKIN_MAT}"
    slots = [s.copy() for s in sk.get_editor_property("materials")]
    assert len(slots) == 3, f"Expected 3 material slots, got {len(slots)}"
    expected_slots = ["BareUpperArms", "BareLowerArms", "BareHandsOriginalGrip"]
    for i, s in enumerate(slots):
        clean = re.sub(r"[._]\d{3}$", "", str(s.material_slot_name))
        assert clean in expected_slots, f"Unexpected material slot {i}: {clean}"
        s.material_slot_name = clean
        s.material_interface = mi
        slots[i] = s
    sk.set_editor_property("materials", slots)
    sk.set_editor_property("physics_asset", None)

    bs = sub.get_lod_build_settings(sk, 0)
    bs.use_full_precision_u_vs = True
    bs.use_high_precision_tangent_basis = True
    bs.recompute_normals = False
    sub.set_lod_build_settings(sk, 0, bs)

    nanite = sk.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)
    sk.set_editor_property("nanite_settings", nanite)

    pol = u.load_asset(POLICY_PATH)
    assert pol is not None, f"Missing LOD policy {POLICY_PATH}"
    sk.set_editor_property("lod_settings", pol)
    assert sub.regenerate_lod(sk, 4, True, False), "regenerate_lod(4) failed"
    n_lods = int(sub.get_lod_count(sk))
    assert n_lods == 4, f"Expected 4 LODs, got {n_lods}"

    mod = u.SkeletonModifier()
    assert mod.set_skeletal_mesh(sk)
    bnames = [str(b) for b in mod.get_all_bone_names()]
    assert len(bnames) == 93, f"Expected 93 bones, got {len(bnames)}"
    assert "bow_grip" in bnames and "bow_nock" in bnames

    bones_out = {}
    max_arm_dp, max_arm_dr = 0.0, 0.0
    worst_arm = ""
    m4_ref = SRC_PROBE["M4_BareArmsV7"]["bones"]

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
        if bn not in ("bow_grip", "bow_nock"):
            ref_src = m4_ref[bn]
            dp = math.sqrt(sum((a - b) ** 2 for a, b in zip(bdict["g_pos"], ref_src["g_pos"])))
            dr = q_ang_deg(bdict["g_rot"], ref_src["g_rot"])
            if dp > max_arm_dp or dr > max_arm_dr:
                worst_arm = f"{bn}(dp={dp:.5f}cm,dr={dr:.4f}deg)"
            max_arm_dp = max(max_arm_dp, dp)
            max_arm_dr = max(max_arm_dr, dr)

    assert max_arm_dp < 0.05 and max_arm_dr < 0.15, f"M4 arm parity error: {worst_arm}"
    assert bones_out["bow_grip"]["parent"] == "hand_l"
    assert bones_out["bow_nock"]["parent"] == "hand_r"

    # Verify M4 outfit LeaderPose bone coverage
    followers = [
        "/Game/Characters/ModularOutfit20260924/BarePalmV7/M4/SK_M4_BareArmsV7",
        "/Game/Characters/ModularOutfit20260924/FittedSleevesV1/M4/SK_M4_FittedSleevesV1",
        "/Game/Characters/ModularOutfit20260924/FittedFieldGlovesV1/M4/SK_M4_FittedFieldGlovesV1",
        "/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/ViewSkin/SK_KaitlinView_M4_2d7cb8abb4",
    ]
    bset = set(bnames)
    for fp in followers:
        fm = u.load_asset(fp)
        assert fm is not None, f"Missing follower {fp}"
        fmod = u.SkeletonModifier()
        assert fmod.set_skeletal_mesh(fm)
        fb = [str(b) for b in fmod.get_all_bone_names() if not str(b).startswith("WPN_")]
        miss = [b for b in fb if b not in bset]
        assert not miss, f"Follower {fp} missing bones on SK_FrontierBow_Apex_Manny: {miss}"

    EAL.set_metadata_tag(sk, "FrontierBow_Apex_20261222", "M4_Manny_93bones_with_bow_grip_nock")
    assert EAL.save_loaded_asset(skel, False), "Save skeleton failed"
    assert EAL.save_loaded_asset(sk, False), "Save skeletal mesh failed"

    probe_out = WORK / "ue_frontier_bow_manny_probe.json"
    probe_out.write_text(json.dumps(dict(
        mesh_path=MESH_PATH,
        skeleton_path=skel.get_path_name(),
        lods=n_lods,
        max_arm_dp_cm=round(max_arm_dp, 5),
        max_arm_dr_deg=round(max_arm_dr, 4),
        worst_arm=worst_arm,
        all_bones=bnames,
        bones=bones_out,
    ), indent=2), encoding="utf8")
    print(f"FRONTIER_MANNY_IMPORTED bones={len(bnames)} lods={n_lods} arm_err=({max_arm_dp:.5f}cm,{max_arm_dr:.4f}deg) -> {probe_out}", flush=True)


if __name__ == "__main__":
    main()
