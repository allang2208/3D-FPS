"""Step 0 (M1911 Deadeye Bounty legendary body): read-only export of the 4 live M1911 rigs
(Single / Left / Dual r / Dual l) with bones, slots, sockets and morph counts, so the Blender CAD
build and the transplant use the exact live reference. No .uasset is modified.

Run:
  UnrealEditor-Cmd.exe D:/FPS3D/FPSGAME/FPSGAME.uproject -run=pythonscript -script=<this> -unattended -NullRHI -nosound -nosplash
"""
import json
from pathlib import Path
import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227")
OUT_DIR = PROD / "RefExport"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SK_TARGETS = [
    ("SK_N9_Manny", "/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny"),
    ("SK_N9_Left", "/Game/Weapons/PistolFamily/R3/M1911/Left/SK_N9_Manny"),
    ("SK_Dual_N9_r", "/Game/Weapons/PistolFamily/R3/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_l", "/Game/Weapons/PistolFamily/R3/M1911/l/SK_Dual_N9_l"),
]
SM_TARGETS = [
    ("SM_M1911_GripSurface", "/Game/Weapons/PistolGripSurface20260927/M1911/SM_M1911_GripSurface"),
]

SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
ACT_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)


def export_fbx(asset, out_path: Path, is_sk: bool) -> bool:
    task = u.AssetExportTask()
    task.object = asset
    task.filename = str(out_path)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    opts = u.FbxExportOption()
    opts.vertex_color = True
    opts.level_of_detail = False
    opts.collision = False
    opts.export_morph_targets = is_sk
    task.options = opts
    # Force the legacy FBX exporter (auto-selection crashed in MeshMergeUtilities on these rigs).
    task.exporter = u.SkeletalMeshExporterFBX() if is_sk else u.StaticMeshExporterFBX()
    ok = u.Exporter.run_asset_export_task(task)
    return bool(ok) and out_path.is_file()


report = {"skeletal": {}, "static": {}}
for tag, pkg in SK_TARGETS:
    sk = u.load_asset(pkg)
    if not sk:
        report["skeletal"][tag] = {"pkg": pkg, "exists": False}
        u.log_warning(f"M1911DE_SK_MISSING {tag} {pkg}")
        continue
    skel = sk.get_editor_property("skeleton")
    mats = []
    for i, m in enumerate(sk.materials):
        mi = m.material_interface
        mats.append({"idx": i, "slot": str(m.material_slot_name), "mat": mi.get_path_name() if mi else ""})
    # NullRHI: no actor spawn (MeshObject assert); bone list is read from the exported FBX in Blender.
    bones = []
    socks = []
    for i in range(sk.num_sockets()):
        s = sk.get_socket_by_index(i)
        loc = s.relative_location
        rot = s.relative_rotation
        socks.append({"name": str(s.socket_name), "bone": str(s.bone_name),
                      "loc": [round(loc.x, 4), round(loc.y, 4), round(loc.z, 4)],
                      "rot": [round(rot.pitch, 4), round(rot.yaw, 4), round(rot.roll, 4)]})
    fbx_ok = export_fbx(sk, OUT_DIR / f"{tag}.fbx", True)
    lod_settings = sk.get_editor_property("lod_settings")
    report["skeletal"][tag] = {
        "pkg": pkg,
        "exists": True,
        "skeleton": skel.get_path_name() if skel else "",
        "lods": sk.get_lod_num() if hasattr(sk, "get_lod_num") else -1,
        "lod_settings": lod_settings.get_path_name() if lod_settings else "",
        "physics_asset": sk.get_editor_property("physics_asset").get_path_name() if sk.get_editor_property("physics_asset") else "",
        "materials": mats,
        "morph_count": len(sk.get_all_morph_target_names()),
        "bone_count": len(bones),
        "bones": bones,
        "mesh_sockets": socks,
        "fbx_exported": fbx_ok,
    }
    u.log(f"M1911DE_SK_EXPORT {tag} ok={fbx_ok} slots={len(mats)} morphs={report['skeletal'][tag]['morph_count']} bones={len(bones)}")

for tag, pkg in SM_TARGETS:
    sm = u.load_asset(pkg)
    if not sm:
        report["static"][tag] = {"pkg": pkg, "exists": False}
        continue
    fbx_ok = export_fbx(sm, OUT_DIR / f"{tag}.fbx", False)
    b = sm.get_bounding_box()
    report["static"][tag] = {"pkg": pkg, "exists": True, "fbx_exported": fbx_ok,
                             "min_cm": [round(b.min.x, 4), round(b.min.y, 4), round(b.min.z, 4)],
                             "max_cm": [round(b.max.x, 4), round(b.max.y, 4), round(b.max.z, 4)]}

(OUT_DIR / "m1911_ref_inspection.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("STEP0_M1911DE_REF_EXPORT_DONE")


if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
