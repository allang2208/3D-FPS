"""Step 0: Export SK_DE50_Manny, SK_Dual_DE50_r, SK_Dual_DE50_l FBX + full bone/slot/socket/morph inspection
for DesertEagleSovereignPyre_20261227, so our Blender 5.1 CAD sculpture matches 100% millimeter precision!
"""
import json
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleSovereignPyre_20261227\RefExport")
OUT_DIR.mkdir(parents=True, exist_ok=True)

MESHES = [
    ("SK_DE50_Manny", "/Game/Weapons/DesertEagle/R13/Single/SK_DE50_Manny"),
    ("SK_Dual_DE50_r", "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/r/SK_Dual_DE50_r"),
    ("SK_Dual_DE50_l", "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/l/SK_Dual_DE50_l"),
    ("SK_DE50_PistolFamily_r", "/Game/Weapons/PistolFamily/R3/DesertEagle/r/SK_Dual_DE50_r"),
    ("SK_DE50_PistolFamily_l", "/Game/Weapons/PistolFamily/R3/DesertEagle/l/SK_Dual_DE50_l"),
]

report = {}
for tag, pkg in MESHES:
    sk = u.load_asset(pkg)
    if not sk:
        report[tag] = {"pkg": pkg, "exists": False}
        continue
    skel = sk.get_editor_property("skeleton")
    mats = []
    for i, m in enumerate(sk.get_editor_property("materials")):
        mi = m.material_interface
        mats.append({
            "idx": i,
            "slot": str(m.material_slot_name),
            "mat": mi.get_path_name() if mi else "",
        })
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
    skel_socks = []
    report[tag] = {
        "pkg": pkg,
        "exists": True,
        "skeleton": skel.get_path_name() if skel else "",
        "lod_num": sk.get_lod_num() if hasattr(sk, "get_lod_num") else -1,
        "materials": mats,
        "morph_count": len(morphs),
        "morphs_sample": morphs[:15],
        "mesh_sockets": socks,
        "skeleton_sockets": skel_socks,
    }
    # Export primary 3 meshes to FBX for Blender reference & exact armature/hand/weight transplant
    if tag in ("SK_DE50_Manny", "SK_Dual_DE50_r", "SK_Dual_DE50_l"):
        fbx_path = OUT_DIR / f"{tag}.fbx"
        task = u.AssetExportTask()
        task.object = sk
        task.filename = str(fbx_path)
        task.automated = True
        task.prompt = False
        task.replace_identical = True
        opts = u.FbxExportOption()
        opts.vertex_color = True
        opts.level_of_detail = False
        opts.collision = False
        opts.export_morph_targets = True
        task.options = opts
        ok = u.Exporter.run_asset_export_task(task)
        report[tag]["fbx_exported"] = bool(ok) and fbx_path.is_file()
        u.log(f"DE50_EXPORT {tag} ok={ok} morphs={len(morphs)} mats={len(mats)} skel={report[tag]['skeleton']}")

(OUT_DIR / "de50_ref_inspection.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("STEP0_DE50_REF_EXPORT_DONE")
