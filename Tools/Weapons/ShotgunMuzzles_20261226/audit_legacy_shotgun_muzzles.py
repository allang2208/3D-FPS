"""Read-only UE 5.8 audit of all 4 legacy shotgun-exclusive muzzle attachments
(shotgun_choke, shotgun_birdcage_flash_hider, shotgun_suppressor, shotgun_duckbill)
across CommonShotgun, Super90 ExtendedTube variants, and Saiga-12K variants.
Zero modifications to any project assets.
"""
import json
from pathlib import Path
import unreal as u

OUT = Path(r"D:/FPS3D/FPSGAME/Work/ShotgunMuzzles_20261226/Audit")
FBX = OUT / "LegacyFBX"
FBX.mkdir(parents=True, exist_ok=True)

MESHES = {
    "Common_Choke": "/Game/Weapons/CommonShotgun/Choke20261015/Meshes/SM_ShotgunChoke_Box01",
    "Common_Birdcage": "/Game/Weapons/CommonShotgun/Birdcage20261015/Meshes/SM_ShotgunBirdcage01",
    "Common_Suppressor": "/Game/Weapons/CommonShotgun/Suppressor20261015/Meshes/SM_ShotgunSuppressor01",
    "Common_Duckbill": "/Game/Weapons/CommonShotgun/DuckbillV2_20261016/Meshes/SM_ShotgunDuckbillV2",
    "Super90_ChokeTubeFit": "/Game/Weapons/Super90/ExtendedTube20261015/Meshes/SM_Super90_ChokeTubeFit",
    "Super90_SuppressorTubeFit": "/Game/Weapons/Super90/ExtendedTube20261015/Meshes/SM_Super90_SuppressorTubeFit",
    "Super90_ExtendedTube": "/Game/Weapons/Super90/ExtendedTube20261015/Meshes/SM_Super90_ExtendedTube",
    "Saiga12K_Choke": "/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_shotgun_choke",
    "Saiga12K_Birdcage": "/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_shotgun_birdcage_flash_hider",
    "Saiga12K_Suppressor": "/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_shotgun_suppressor",
    "Saiga12K_Duckbill": "/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_shotgun_duckbill",
}

def export_fbx(obj, dst):
    task = u.AssetExportTask()
    task.object = obj
    task.filename = str(dst)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    opt = u.FbxExportOption()
    opt.vertex_color = False
    opt.level_of_detail = False
    opt.collision = False
    task.options = opt
    return bool(u.Exporter.run_asset_export_task(task))

rep = {}
for k, path in MESHES.items():
    sm = u.load_asset(path)
    if not sm:
        rep[k] = {"missing": path}
        u.log_warning(f"MISSING {k} -> {path}")
        continue
    bb = sm.get_bounding_box()
    mn = [round(bb.min.x, 4), round(bb.min.y, 4), round(bb.min.z, 4)]
    mx = [round(bb.max.x, 4), round(bb.max.y, 4), round(bb.max.z, 4)]
    sz = [round(mx[i] - mn[i], 4) for i in range(3)]
    tris = sm.get_num_triangles(0) if hasattr(sm, "get_num_triangles") else -1
    lods = sm.get_num_lods() if hasattr(sm, "get_num_lods") else -1
    mats = [str(m.material_slot_name) for m in sm.static_materials]
    socks = {}
    for sname in ("Muzzle", "AimGuide"):
        s = sm.find_socket(sname)
        if s:
            loc = s.get_editor_property("relative_location")
            socks[sname] = [round(loc.x, 4), round(loc.y, 4), round(loc.z, 4)]
    fn = FBX / f"{k}.fbx"
    exp = export_fbx(sm, fn)
    rep[k] = {
        "asset": path,
        "min_cm": mn,
        "max_cm": mx,
        "size_cm": sz,
        "tris0": tris,
        "lods": lods,
        "mats": mats,
        "sockets": socks,
        "fbx": str(fn) if exp else None,
    }
    u.log(f"SG_AUDIT {k:26s} tris={tris} lods={lods} min={mn} max={mx} size={sz} socks={socks}")

(OUT / "legacy_shotgun_muzzles_audit.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("SG_AUDIT_DONE")
