"""Step 0: Export live M1911 (SK_N9_Manny, Dual_N9_{r,l}, Left) & key attachments (GripSurface, Muzzles, Optics, Mag, Laser)
to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M1911SplitBolt_20261227/RefExport/ for millimeter-exact CAD modeling.
Read-only against UE assets (zero .uasset modifications!).
"""
import json
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\RefExport")
OUT_DIR.mkdir(parents=True, exist_ok=True)

SK_TARGETS = [
    ("SK_N9_Manny", "/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny"),
    ("SK_Dual_N9_r", "/Game/Weapons/PistolFamily/R3/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_l", "/Game/Weapons/PistolFamily/R3/M1911/l/SK_Dual_N9_l"),
    ("SK_N9_Left", "/Game/Weapons/PistolFamily/R3/M1911/Left/SK_N9_Manny"),
]

SM_TARGETS = [
    ("SM_M1911_GripSurface", "/Game/Weapons/PistolGripSurface20260927/M1911/SM_M1911_GripSurface"),
    ("SM_M1911_Ext", "/Game/Weapons/PistolFamily/R3/M1911/SM_M1911_Ext"),
    ("SM_N9_WorldMag", "/Game/Weapons/NightjarN9/R5/Assembly/SM_N9_WorldMag"),
    ("SM_NT4S_M1911", "/Game/Weapons/Suppressors_20261220/Meshes/SM_NT4S_M1911"),
    ("SM_VEX30M_M1911", "/Game/Weapons/Suppressors_20261220/Meshes/SM_VEX30M_M1911"),
    ("SM_M73B_M1911", "/Game/Weapons/MuzzleBrakes_20261220/Meshes/SM_M73B_M1911"),
    ("SM_KRS42_M1911", "/Game/Weapons/MuzzleBrakes_20261220/Meshes/SM_KRS42_M1911"),
    ("SM_M1911_holographic", "/Game/Weapons/M1911/CompactFit20260913/Meshes/SM_M1911_holographic"),
    ("SM_M1911_panoramic_red_dot", "/Game/Weapons/M1911/SculptedMount20260913/Meshes/SM_M1911_panoramic_red_dot"),
    ("SM_M1911_Laser_DualFit", "/Game/Weapons/TacticalDevices20260913/DualFit20261008/M1911/SM_laser_1"),
]

# Also locate upgraded RL01 M1911 laser mesh dynamically if present
reg = u.AssetRegistryHelpers.get_asset_registry()
for ad in reg.get_assets_by_path("/Game/Weapons", recursive=True):
    aname = str(ad.asset_name)
    if aname in ("SM_RL01_M1911_1", "SM_FL01_M1911_1", "SM_HX10_M1911", "SM_RD01_M1911"):
        SM_TARGETS.append((aname, str(ad.package_name)))

report = {"skeletal": {}, "static": {}}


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
    ok = u.Exporter.run_asset_export_task(task)
    return bool(ok) and out_path.is_file()


for tag, pkg in SK_TARGETS:
    sk = u.load_asset(pkg)
    if not sk:
        report["skeletal"][tag] = {"pkg": pkg, "exists": False}
        continue
    skel = sk.get_editor_property("skeleton")
    mats = []
    for i, m in enumerate(sk.get_editor_property("materials")):
        mi = m.material_interface
        mats.append({"idx": i, "slot": str(m.material_slot_name), "mat": mi.get_path_name() if mi else ""})
    morphs = [str(mt.get_name()) for mt in sk.get_editor_property("morph_targets")]
    socks = []
    for i in range(sk.num_sockets()):
        s = sk.get_socket_by_index(i)
        loc = s.relative_location
        rot = s.relative_rotation
        socks.append({
            "name": str(s.socket_name),
            "bone": str(s.bone_name),
            "loc": [round(loc.x, 4), round(loc.y, 4), round(loc.z, 4)],
            "rot": [round(rot.pitch, 4), round(rot.yaw, 4), round(rot.roll, 4)],
        })
    fbx_ok = False
    if tag in ("SK_N9_Manny", "SK_Dual_N9_r", "SK_Dual_N9_l"):
        fbx_ok = export_fbx(sk, OUT_DIR / f"{tag}.fbx", True)
    report["skeletal"][tag] = {
        "pkg": pkg,
        "exists": True,
        "skeleton": skel.get_path_name() if skel else "",
        "lod_num": sk.get_lod_num() if hasattr(sk, "get_lod_num") else -1,
        "materials": mats,
        "morph_count": len(morphs),
        "morphs_sample": morphs[:12],
        "mesh_sockets": socks,
        "fbx_exported": fbx_ok,
    }
    u.log(f"M1911_SK_EXPORT {tag} ok={fbx_ok} mats={len(mats)} morphs={len(morphs)}")

for tag, pkg in SM_TARGETS:
    sm = u.load_asset(pkg)
    if not sm:
        # fallback try finding RL01 path if different folder
        report["static"][tag] = {"pkg": pkg, "exists": False}
        u.log(f"M1911_SM_MISSING {tag} {pkg}")
        continue
    fbx_ok = export_fbx(sm, OUT_DIR / f"{tag}.fbx", False)
    b = sm.get_bounding_box()
    socks = []
    for i in range(sm.get_num_sockets() if hasattr(sm, "get_num_sockets") else 0):
        s = sm.get_socket_by_index(i)
        loc = s.relative_location
        socks.append({"name": str(s.socket_name), "loc_cm": [round(loc.x, 4), round(loc.y, 4), round(loc.z, 4)]})
    report["static"][tag] = {
        "pkg": pkg,
        "exists": True,
        "fbx_exported": fbx_ok,
        "min_cm": [round(b.min.x, 4), round(b.min.y, 4), round(b.min.z, 4)],
        "max_cm": [round(b.max.x, 4), round(b.max.y, 4), round(b.max.z, 4)],
        "sockets": socks,
    }
    u.log(f"M1911_SM_EXPORT {tag} ok={fbx_ok} min={report['static'][tag]['min_cm']} max={report['static'][tag]['max_cm']}")

(OUT_DIR / "m1911_ref_inspection.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("STEP0_M1911_REF_EXPORT_DONE")
