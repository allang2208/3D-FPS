r"""Phase-2 Step 1: Immutable SHA-256 Backup + FBX Export + Metadata Audit for ALL 5 Non-Rifle Long Guns:
  - M249      : /Game/Weapons/M249/SK_M249_V7
  - PKM       : /Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular
  - LMG-201   : /Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10
  - Saiga 12K : /Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny
  - M24 (ONLY Advanced Action independent-grip chassis — SK_M24_MotionV9 factory stock stays 100% untouched!):
      * SM_M24_AdvancedFront_ForIndependentGrip (reference + trigger-guard inspection)
      * SM_M24_ReceiverStock_Advanced           (skeleton stock chassis)
      * SM_M24_CarbonSpine_Advanced             (carbon spine chassis)
      * SM_M24_PistolGrip_Default               (default vertical pistol grip)
      * SK_M24_MotionV9                         (READ-ONLY export for D3D12 verification — NEVER overwritten!)
"""
import hashlib, json, shutil
from pathlib import Path
import unreal as u

WORK_DIR   = Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_Phase2")
EXP_SK_DIR = WORK_DIR / "ExportedSK"
EXP_SM_DIR = WORK_DIR / "ExportedSM"
BACKUP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\RearGripUnifiedStandard_20261225\Backup_Phase2_20261225")
CONTENT_ROOT = Path(r"D:\FPS3D\FPSGAME\Content")

for d in (WORK_DIR, EXP_SK_DIR, EXP_SM_DIR, BACKUP_DIR):
    d.mkdir(parents=True, exist_ok=True)

SK_TARGETS = {
    "m249":      "/Game/Weapons/M249/SK_M249_V7",
    "pkm":       "/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular",
    "lmg201":    "/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10",
    "saiga12k":  "/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny",
    "m24_ro":    "/Game/Weapons/M24/MotionMagazine20261027/SK_M24_MotionV9",  # READ-ONLY!
}

SM_TARGETS = {
    "m24_adv_front":    "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_AdvancedFront_ForIndependentGrip",
    "m24_adv_full":     "/Game/Weapons/M24/AdvancedAction20261029/Meshes/SM_M24_m24_advanced_action",  # reference
    "m24_skel_adv":     "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_ReceiverStock_Advanced",
    "m24_carbon_adv":   "/Game/Weapons/M24/CarbonSpine20261104/Meshes/SM_M24_CarbonSpine_Advanced",
    "m24_grip_default": "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_PistolGrip_Default",
}

actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def ue_to_disk(ue_path: str) -> Path:
    assert ue_path.startswith("/Game/")
    return CONTENT_ROOT / (ue_path[len("/Game/"):].replace("/", "\\") + ".uasset")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def export_fbx(obj, out_path: Path):
    task = u.AssetExportTask()
    task.set_editor_property("object", obj)
    task.set_editor_property("filename", str(out_path))
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_identical", True)
    task.set_editor_property("prompt", False)
    opts = u.FbxExportOption()
    opts.set_editor_property("fbx_export_compatibility", u.FbxExportCompatibility.FBX_2013)
    opts.set_editor_property("ascii", False)
    opts.set_editor_property("level_of_detail", False)
    opts.set_editor_property("collision", False)
    opts.set_editor_property("export_morph_targets", True)
    task.set_editor_property("options", opts)
    ok = u.Exporter.run_asset_export_task(task)
    assert ok and out_path.exists(), f"FBX export failed: {out_path}"


def tf_dict(tf: u.Transform) -> dict:
    t = tf.translation; q = tf.rotation; s = tf.scale3d
    return {
        "t": [round(float(t.x), 4), round(float(t.y), 4), round(float(t.z), 4)],
        "q": [round(float(q.x), 6), round(float(q.y), 6), round(float(q.z), 6), round(float(q.w), 6)],
        "s": [round(float(s.x), 4), round(float(s.y), 4), round(float(s.z), 4)],
    }


manifest = {"skeletal": {}, "static": {}}
backup_records = []

for key, ue_p in SK_TARGETS.items():
    sk = u.load_asset(ue_p)
    assert sk is not None, f"Failed to load {ue_p}"
    disk_p = ue_to_disk(ue_p)
    assert disk_p.exists(), f"Missing on disk: {disk_p}"
    bk_p = BACKUP_DIR / f"sk_{key}__{disk_p.name}"
    if key != "m24_ro" and not bk_p.exists():
        shutil.copy2(disk_p, bk_p)
    digest = sha256_file(disk_p)
    if key != "m24_ro":
        backup_records.append({"key": key, "ue_path": ue_p, "disk_path": str(disk_p), "backup_path": str(bk_p), "sha256": digest})

    fbx_p = EXP_SK_DIR / f"{key}.fbx"
    export_fbx(sk, fbx_p)

    act = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0,0,0), u.Rotator(0,0,0))
    comp = act.skeletal_mesh_component; comp.set_skeletal_mesh_asset(sk)
    nb = comp.get_num_bones()
    wr_tf = tf_dict(comp.get_socket_transform(u.Name("WPN_root"), u.RelativeTransformSpace.RTS_COMPONENT)) if comp.get_bone_index(u.Name("WPN_root")) >= 0 else None
    wt_tf = tf_dict(comp.get_socket_transform(u.Name("WPN_Trigger"), u.RelativeTransformSpace.RTS_COMPONENT)) if comp.get_bone_index(u.Name("WPN_Trigger")) >= 0 else None
    # For M24, also capture M24Attachments::Mount bones!
    m24_bones = {}
    if key == "m24_ro":
        for bn in ("WPN_root", "WPN_RearSight", "WPN_FrontSight", "WPN_SOCKET_Magazine"):
            if comp.get_bone_index(u.Name(bn)) >= 0:
                m24_bones[bn] = tf_dict(comp.get_socket_transform(u.Name(bn), u.RelativeTransformSpace.RTS_COMPONENT))
    actor_sub.destroy_actor(act)

    mats = [{"idx": i, "slot": str(m.material_slot_name), "mat": m.material_interface.get_path_name() if m.material_interface else None} for i, m in enumerate(sk.materials)]
    lod_s = sk.get_editor_property("lod_settings")
    manifest["skeletal"][key] = {
        "ue_path": ue_p, "disk_path": str(disk_p), "backup_path": str(bk_p) if key != "m24_ro" else None,
        "sha256": digest, "skeleton": sk.skeleton.get_path_name() if sk.skeleton else None,
        "num_bones": nb, "num_morphs": len(sk.get_all_morph_target_names()),
        "lod_settings": lod_s.get_path_name() if lod_s else None,
        "materials": mats, "wpn_root_comp": wr_tf, "wpn_trigger_comp": wt_tf,
        "m24_bones": m24_bones, "fbx_path": str(fbx_p),
    }
    u.log(f"EXP_SK {key:10s} bones={nb:3d} morphs={len(sk.get_all_morph_target_names()):2d} mats={len(mats)} wr_s={wr_tf['s'] if wr_tf else None} trig={wt_tf is not None} slots={[m['slot'] for m in mats]}")

for key, ue_p in SM_TARGETS.items():
    sm = u.load_asset(ue_p)
    assert sm is not None, f"Failed to load {ue_p}"
    disk_p = ue_to_disk(ue_p)
    assert disk_p.exists(), f"Missing on disk: {disk_p}"
    bk_p = BACKUP_DIR / f"sm_{key}__{disk_p.name}"
    if key != "m24_adv_full" and not bk_p.exists():
        shutil.copy2(disk_p, bk_p)
    digest = sha256_file(disk_p)
    if key != "m24_adv_full":
        backup_records.append({"key": key, "ue_path": ue_p, "disk_path": str(disk_p), "backup_path": str(bk_p), "sha256": digest})

    fbx_p = EXP_SM_DIR / f"{key}.fbx"
    export_fbx(sm, fbx_p)
    mats = [{"idx": i, "slot": str(m.material_slot_name), "mat": m.material_interface.get_path_name() if m.material_interface else None} for i, m in enumerate(sm.static_materials)]
    manifest["static"][key] = {
        "ue_path": ue_p, "disk_path": str(disk_p), "backup_path": str(bk_p) if key != "m24_adv_full" else None,
        "sha256": digest, "tris0": sm.get_num_triangles(0), "lods": sm.get_num_lods(),
        "materials": mats, "fbx_path": str(fbx_p),
    }
    u.log(f"EXP_SM {key:18s} tris={sm.get_num_triangles(0):6d} lods={sm.get_num_lods()} slots={[m['slot'] for m in mats]}")

(WORK_DIR / "phase2_export_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
(BACKUP_DIR / "phase2_backup_manifest.json").write_text(json.dumps(backup_records, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("PHASE2_STEP1_BACKUP_AND_EXPORT_DONE")
