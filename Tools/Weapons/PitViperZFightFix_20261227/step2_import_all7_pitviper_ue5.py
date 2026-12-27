r"""Step 2 — UE 5.8 -NullRHI Formal Re-Import & Hard Regression Gate for ALL 7 Pit Viper 2011 SkeletalMeshes (`PitViperZFightFix_20261227`).

Preserves 100% of:
  - Skeleton, PhysicsAsset, LODSettings, PostProcessAnimBlueprint
  - ALL 67 MorphTargets on `SK_PitViper2011_Manny` and ALL 8 MorphTargets on all 6 dual SKs
  - ALL 110 / 109 Bones (`WPN_root`, `WPN_Slide`, `WPN_MagRelease`, `WPN_Trigger`, `WPN_Safety`, etc.)
  - ALL 14 Material Slot names & MaterialInterface bindings (incl. `MI_BareSkinV10` [0,1,2] and `SlideRear20261218/MI_PV2_Upper`)
  - 4 LODs (`DA_FactoryWeapon_LOD` or original `lod_settings`)
"""
import json
from pathlib import Path
import unreal as u

WORK_DIR = Path(r"D:\FPS3D\FPSGAME\Work\PitViperZFightFix_20261227")
ART_PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PitViperZFightFix_20261227")
LIVE_MAN = json.loads((WORK_DIR / "live_pre_edit_manifest.json").read_text(encoding="utf-8"))
STEP1    = json.loads((WORK_DIR / "step1_fix_report.json").read_text(encoding="utf-8"))

REV_TAG = "PitViperZFightFix_20261227"
E       = u.EditorAssetLibrary
AT      = u.AssetToolsHelpers.get_asset_tools()
SK_SUB  = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
ACT_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)
DEFAULT_WEAPON_LOD = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")

receipt = {"rev": REV_TAG, "skeletal": {}, "PASS": True}

for row in STEP1["rows"]:
    key = row["key"]
    live = LIVE_MAN["skeletal"][key]
    ue_path = live["ue_path"]
    dest_dir, dest_name = ue_path.rsplit("/", 1)
    fbx_file = row["fbx_out"]
    assert Path(fbx_file).exists(), f"Missing {fbx_file}"

    orig_sk = u.load_asset(ue_path)
    assert orig_sk is not None, f"Missing SK {ue_path}"
    orig_lod_settings = orig_sk.get_editor_property("lod_settings")
    orig_phys_asset   = orig_sk.get_editor_property("physics_asset")
    orig_pp_abp       = orig_sk.get_editor_property("post_process_anim_blueprint")
    orig_bounds_ext   = orig_sk.get_editor_property("positive_bounds_extension")
    orig_bounds_neg   = orig_sk.get_editor_property("negative_bounds_extension")
    skel = u.load_asset(live["skeleton"].split(".")[0])
    assert skel is not None, f"Missing skeleton for {key}"

    expected_slots = []
    for m_desc in live["materials"]:
        sn = m_desc["slot"]
        mp = m_desc["mat"].split(".")[0]
        mi = u.load_asset(mp)
        assert mi is not None, f"Missing mat {mp} for {key}:{sn}"
        expected_slots.append((sn, mi))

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
    assert sk_new is not None, f"Reload failed for {ue_path}"
    sk_new.set_editor_property("lod_settings", orig_lod_settings or DEFAULT_WEAPON_LOD)
    if orig_phys_asset is not None:
        sk_new.set_editor_property("physics_asset", orig_phys_asset)
    if orig_pp_abp is not None:
        sk_new.set_editor_property("post_process_anim_blueprint", orig_pp_abp)
    sk_new.set_editor_property("positive_bounds_extension", orig_bounds_ext)
    sk_new.set_editor_property("negative_bounds_extension", orig_bounds_neg)

    new_mats = list(sk_new.materials)
    assert len(new_mats) == len(expected_slots), f"Slot count mismatch on {key}: {len(new_mats)} != {len(expected_slots)}"
    for idx, (sn, mi) in enumerate(expected_slots):
        new_mats[idx].material_slot_name = u.Name(sn)
        new_mats[idx].material_interface = mi
    sk_new.materials = new_mats

    if int(SK_SUB.get_lod_count(sk_new)) < 4:
        SK_SUB.regenerate_lod(sk_new, 4, True)

    E.set_metadata_tag(sk_new, "PitViperFixRev", REV_TAG)
    assert E.save_loaded_asset(sk_new, False), f"Save failed on {ue_path}"

    # Hard regression gate (including EXACT root bone name & zero extra *_001 bones!)
    got_morphs = len(sk_new.get_all_morph_target_names())
    got_lods   = int(SK_SUB.get_lod_count(sk_new))
    act = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    comp = act.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk_new)
    got_bones = int(comp.get_num_bones())
    got_bone_names = [str(comp.get_bone_name(i)) for i in range(got_bones)]
    bad_001_bones = [bn for bn in got_bone_names if bn.endswith("_001") or ".001" in bn]
    expected_root = dest_name  # SK_PitViper2011_Manny / SK_Dual_PitViper2011_l / SK_Dual_PitViper2011_r
    root_ok = (len(got_bone_names) > 0 and got_bone_names[0] == expected_root and len(bad_001_bones) == 0)
    req_bones_ok = all(comp.get_bone_index(u.Name(b)) >= 0 for b in ("WPN_root", "WPN_Slide", "WPN_MagRelease", "WPN_Trigger", "WPN_Safety"))
    ACT_SUB.destroy_actor(act)

    now_arm_idxs = [i for i, m in enumerate(sk_new.materials) if m.material_interface and "bareskinv10" in m.material_interface.get_path_name().lower()]
    none_mats = sum(1 for m in sk_new.materials if m.material_interface is None)
    passed = (
        got_morphs == live["num_morphs"]
        and got_bones == live["num_bones"]
        and root_ok
        and req_bones_ok
        and got_lods >= 4
        and none_mats == 0
        and now_arm_idxs == [0, 1, 2]
        and len(sk_new.materials) == 14
    )
    u.log(f"SK_GATE_OK {key:13s} root={got_bone_names[0] if got_bone_names else 'NONE'} bad001={bad_001_bones} morphs={got_morphs}/{live['num_morphs']} bones={got_bones}/{live['num_bones']} lods={got_lods} req_bones={req_bones_ok} BareSkinV10={now_arm_idxs} PASS={passed}")
    assert passed, f"HARD GATE FAILED on {key}! root_ok={root_ok} bad001={bad_001_bones}"
    receipt["skeletal"][key] = {
        "ue_path": ue_path,
        "morphs": f"{got_morphs}/{live['num_morphs']}",
        "bones": f"{got_bones}/{live['num_bones']}",
        "lods": got_lods,
        "bareskinv10_indices": now_arm_idxs,
        "mats": len(sk_new.materials),
        "deleted_faces": row["deleted_faces"],
        "x_inset_verts": row["x_inset_verts"],
        "zfight_before_redcircle": row["zfight_before_redcircle"],
        "zfight_after_redcircle": row["zfight_after_redcircle"],
        "PASS": True,
    }

(ART_PROD / "ue5_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
(WORK_DIR / "ue5_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log("STEP2_ALL7_IMPORT_DONE")
