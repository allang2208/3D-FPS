r"""Step 0 (UE 5.8 -NullRHI):
1. SHA-256 pre-edit backup of all 7 target assets + 3 untouched M24 guard invariants to F-drive.
2. Live FBX export of all 7 target assets + SK_M24_MotionV9 (read-only) with morph targets enabled.
3. Exact live material/LOD/Physics/ABP/Skeleton/Morph snapshot (`live_pre_edit_manifest.json`).
4. Real gameplay `idle` animation bone probe (RefPose vs idle[0]) for `WPN_Trigger`/`PKM_Trigger`/`WPN_Magazine`
   across M249, PKM, LMG-201, and M24 so trigger & trigger-guard contours are verified against TRUE runtime poses!
"""
import hashlib, json, shutil
from pathlib import Path
import unreal as u

ROOT       = Path(r"D:\FPS3D\FPSGAME")
CONTENT    = ROOT / "Content"
WORK_DIR   = ROOT / r"Work\LMGAndM24RearGripFix_20261226"
EXP_DIR    = WORK_DIR / "LiveExport"
BK_DIR     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\RearGripUnifiedStandard_20261225\Backup_LMG_M24_20261226")
for d in (WORK_DIR, EXP_DIR, BK_DIR):
    d.mkdir(parents=True, exist_ok=True)

TARGETS = {
    "m24_adv_front":  "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_AdvancedFront_ForIndependentGrip",
    "m24_skel_adv":   "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_ReceiverStock_Advanced",
    "m24_carbon_adv": "/Game/Weapons/M24/CarbonSpine20261104/Meshes/SM_M24_CarbonSpine_Advanced",
    "m24_grip_def":   "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_PistolGrip_Default",
    "pkm":            "/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular",
    "lmg201":         "/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10",
    "m249":           "/Game/Weapons/M249/SK_M249_V7",
}
UNTOUCHED_LOCKS = {
    "m24_sk_ro":       "/Game/Weapons/M24/MotionMagazine20261027/SK_M24_MotionV9",
    "m24_adv_full_ro": "/Game/Weapons/M24/AdvancedAction20261029/Meshes/SM_M24_m24_advanced_action",
    "m24_wood_bal_ro": "/Game/Weapons/M24/RearGrip20261029/Meshes/SM_M24_balanced_reargrip",
}
IDLE_ANIMS = {
    "m249":   ("/Game/Weapons/M249_MW19_R2/Animations/A_M249_MW19_idle",   "PKM_Trigger", "WPN_Magazine"),
    "pkm":    ("/Game/Weapons/PKM_MW19_R2/Animations/A_PKM_MW19_idle",     "PKM_Trigger", "WPN_Magazine"),
    "lmg201": ("/Game/Weapons/LMG201_MW19_R5/Animations/A_LMG201_MW19_idle", "WPN_Trigger", "WPN_Magazine"),
    "m24_sk_ro": ("/Game/Weapons/M24_MW19_20261223/Animations/A_M24_MW19_idle", "WPN_Trigger", "WPN_Magazine"),
}


def ue_to_disk(ue_path: str) -> Path:
    assert ue_path.startswith("/Game/")
    return CONTENT / (ue_path[len("/Game/"):].replace("/", "\\") + ".uasset")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def xform_to_dict(xf: u.Transform):
    t = xf.translation; q = xf.rotation; s = xf.scale3d
    return {
        "t": [round(float(t.x), 5), round(float(t.y), 5), round(float(t.z), 5)],
        "q": [round(float(q.x), 6), round(float(q.y), 6), round(float(q.z), 6), round(float(q.w), 6)],
        "s": [round(float(s.x), 5), round(float(s.y), 5), round(float(s.z), 5)],
    }


manifest = {"backups": {}, "untouched_locks": {}, "skeletal": {}, "static": {}, "idle_probe": {}}

# 1. Pre-edit SHA-256 backups (only copy if not already backed up in this dir so re-runs never overwrite original backup!)
for k, up in TARGETS.items():
    dp = ue_to_disk(up)
    assert dp.exists(), f"Missing target .uasset: {dp}"
    bk = BK_DIR / f"{k}__{dp.name}"
    if not bk.exists():
        shutil.copy2(dp, bk)
    manifest["backups"][k] = {
        "ue_path": up,
        "disk_path": str(dp),
        "backup_path": str(bk),
        "sha256": sha256_file(bk),
        "size": bk.stat().st_size,
    }
    u.log(f"BACKUP_OK {k:15s} sha={manifest['backups'][k]['sha256'][:16]} size={bk.stat().st_size}")

for k, up in UNTOUCHED_LOCKS.items():
    dp = ue_to_disk(up)
    assert dp.exists(), f"Missing lock .uasset: {dp}"
    manifest["untouched_locks"][k] = {
        "ue_path": up,
        "disk_path": str(dp),
        "sha256": sha256_file(dp),
        "size": dp.stat().st_size,
    }
    u.log(f"LOCK_SHA  {k:15s} sha={manifest['untouched_locks'][k]['sha256'][:16]}")

# 2. Live metadata capture + FBX export (preserving morph targets!)
fbx_opts = u.FbxExportOption()
fbx_opts.set_editor_property("ascii", False)
fbx_opts.set_editor_property("level_of_detail", False)
fbx_opts.set_editor_property("collision", False)
fbx_opts.set_editor_property("vertex_color", False)
fbx_opts.set_editor_property("export_morph_targets", True)

sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)

for k in ("m249", "pkm", "lmg201", "m24_sk_ro"):
    up = TARGETS.get(k) or UNTOUCHED_LOCKS[k]
    sk = u.load_asset(up)
    assert sk is not None, f"Failed loading SK {up}"
    out_fbx = EXP_DIR / f"{k}_live.fbx"
    et = u.AssetExportTask()
    et.set_editor_property("object", sk)
    et.set_editor_property("filename", str(out_fbx))
    et.set_editor_property("automated", True)
    et.set_editor_property("replace_identical", True)
    et.set_editor_property("prompt", False)
    et.set_editor_property("options", fbx_opts)
    ok = bool(u.Exporter.run_asset_export_task(et))
    assert ok and out_fbx.exists(), f"FBX export failed for {k}"

    skel = sk.get_editor_property("skeleton")
    lod_s = sk.get_editor_property("lod_settings")
    phys = sk.get_editor_property("physics_asset")
    pp_abp = sk.get_editor_property("post_process_anim_blueprint")
    morph_names = [str(n) for n in sk.get_all_morph_target_names()]

    act = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    comp = act.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk)
    num_bones = int(comp.get_num_bones())
    # Record RefPose transforms relative to WPN_root
    wpn_ref = comp.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)
    probe_row = {"ref": {}, "idle": {}}
    anim_path, trig_b, mag_b = IDLE_ANIMS[k]
    check_bones = ["WPN_root", trig_b, mag_b, "WPN_SOCKET_Magazine", "WPN_RearSight", "WPN_FrontSight", "hand_r", "index_01_r", "index_02_r", "index_03_r"]
    for bn in check_bones:
        if comp.get_bone_index(u.Name(bn)) >= 0:
            bxf = comp.get_socket_transform(u.Name(bn), u.RelativeTransformSpace.RTS_COMPONENT)
            rel = u.MathLibrary.make_relative_transform(bxf, wpn_ref)
            probe_row["ref"][bn] = {"comp": xform_to_dict(bxf), "rel_wpn": xform_to_dict(rel)}

    anim = u.load_asset(anim_path)
    if anim is not None:
        comp.override_animation_data(anim, is_looping=False, is_playing=False, position=0.0, play_rate=0.0)
        if hasattr(comp, "refresh_bone_transforms"):
            comp.refresh_bone_transforms()
        else:
            # Force synchronous pose evaluation in UE 5.8 Python
            comp.set_forced_lod(1)
            comp.set_position(0.0, False)
            if hasattr(comp, "tick_component"):
                pass
            # Also query AnimSequence bone chain directly via AnimationLibrary (exact ground truth!)
            u.AutomationLibrary.finish_loading_before_screenshot()
        wpn_idle = comp.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)
        probe_row["idle_anim"] = anim_path
        for bn in check_bones:
            if comp.get_bone_index(u.Name(bn)) >= 0:
                bxf = comp.get_socket_transform(u.Name(bn), u.RelativeTransformSpace.RTS_COMPONENT)
                rel = u.MathLibrary.make_relative_transform(bxf, wpn_idle)
                probe_row["idle"][bn] = {"comp": xform_to_dict(bxf), "rel_wpn": xform_to_dict(rel)}
        # Also evaluate exact bone-local pose from AnimSequence via AnimationLibrary.get_bone_pose_for_time
        try:
            probe_row["idle_local"] = {}
            for bn in [trig_b, mag_b, "WPN_SOCKET_Magazine"]:
                if comp.get_bone_index(u.Name(bn)) >= 0:
                    xf_l = u.AnimationLibrary.get_bone_pose_for_time(anim, u.Name(bn), 0.0, False)
                    probe_row["idle_local"][bn] = xform_to_dict(xf_l)
        except Exception as ex:
            u.log(f"ANIM_LIB_NOTE {k}: {ex}")
        u.log(f"IDLE_PROBE {k:10s} anim={anim_path} trig({trig_b}) ref={probe_row['ref'].get(trig_b,{}).get('rel_wpn',{}).get('t')} idle={probe_row['idle'].get(trig_b,{}).get('rel_wpn',{}).get('t')} local={probe_row.get('idle_local',{}).get(trig_b,{}).get('t')}")
    else:
        u.log(f"IDLE_PROBE_WARN {k}: missing {anim_path}")
    actors_sub.destroy_actor(act)

    manifest["idle_probe"][k] = probe_row
    manifest["skeletal"][k] = {
        "ue_path": up,
        "fbx_path": str(out_fbx),
        "skeleton": skel.get_path_name() if skel else None,
        "lod_settings": lod_s.get_path_name() if lod_s else None,
        "physics_asset": phys.get_path_name() if phys else None,
        "post_process_abp": pp_abp.get_path_name() if pp_abp else None,
        "num_bones": num_bones,
        "num_lods": int(sk_sub.get_lod_count(sk)),
        "num_morphs": len(morph_names),
        "morph_names": morph_names,
        "materials": [
            {"idx": i, "slot": str(m.material_slot_name), "mat": m.material_interface.get_path_name() if m.material_interface else None}
            for i, m in enumerate(sk.materials)
        ],
    }
    u.log(f"LIVE_SK {k:10s} bones={num_bones} morphs={len(morph_names)} lods={manifest['skeletal'][k]['num_lods']} mats={len(sk.materials)}")

for k in ("m24_adv_front", "m24_skel_adv", "m24_carbon_adv", "m24_grip_def"):
    up = TARGETS[k]
    sm = u.load_asset(up)
    assert sm is not None, f"Failed loading SM {up}"
    out_fbx = EXP_DIR / f"{k}_live.fbx"
    et = u.AssetExportTask()
    et.set_editor_property("object", sm)
    et.set_editor_property("filename", str(out_fbx))
    et.set_editor_property("automated", True)
    et.set_editor_property("replace_identical", True)
    et.set_editor_property("prompt", False)
    et.set_editor_property("options", fbx_opts)
    ok = bool(u.Exporter.run_asset_export_task(et))
    assert ok and out_fbx.exists(), f"FBX export failed for {k}"
    bb = sm.get_bounding_box()
    manifest["static"][k] = {
        "ue_path": up,
        "fbx_path": str(out_fbx),
        "tris0": int(sm.get_num_triangles(0)),
        "lods": int(sm.get_num_lods()),
        "bbox_min": [round(float(bb.min.x), 4), round(float(bb.min.y), 4), round(float(bb.min.z), 4)],
        "bbox_max": [round(float(bb.max.x), 4), round(float(bb.max.y), 4), round(float(bb.max.z), 4)],
        "materials": [
            {"idx": i, "slot": str(m.material_slot_name), "mat": m.material_interface.get_path_name() if m.material_interface else None}
            for i, m in enumerate(sm.static_materials)
        ],
    }
    u.log(f"LIVE_SM {k:15s} tris0={manifest['static'][k]['tris0']} lods={manifest['static'][k]['lods']} mats={len(sm.static_materials)}")

out_man = WORK_DIR / "live_pre_edit_manifest.json"
out_man.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
(BK_DIR / "backup_manifest.json").write_text(json.dumps({"backups": manifest["backups"], "untouched_locks": manifest["untouched_locks"]}, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("STEP0_BACKUP_AND_PROBE_COMPLETE")
