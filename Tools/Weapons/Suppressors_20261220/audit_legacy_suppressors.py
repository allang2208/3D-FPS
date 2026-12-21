"""Read-only UE 5.8 audit of the 3 universal legacy suppressors (suppressor, tactical_suppressor, multi_caliber_suppressor)."""
import json
from pathlib import Path
import unreal as u

OUT = Path(r"D:/FPS3D/FPSGAME/Work/Suppressors_20261220/Audit")
FBX = OUT / "LegacyFBX"
FBX.mkdir(parents=True, exist_ok=True)

MESHES = {
    "M4_suppressor": "/Game/Weapons/M4MuzzlesV1/SM_M4_suppressor",
    "M4_tactical_suppressor": "/Game/Weapons/TacticalSuppressor20260913/M4/SM_TacticalSuppressor",
    "Common_multi_caliber_suppressor": "/Game/Weapons/CommonHK41620260930/Meshes/SM_Common_multi_caliber_suppressor",
    "M1911_suppressor": "/Game/Weapons/M1911/CompactFit20260913/Meshes/SM_M1911_suppressor",
    "M1911_tactical_suppressor": "/Game/Weapons/TacticalSuppressor20260913/M1911/SM_TacticalSuppressor",
    "Pistol_multi_caliber_suppressor": "/Game/Weapons/CommonHK41620260930/Meshes/SM_Pistol_multi_caliber_suppressor",
    "SVD_suppressor": "/Game/Weapons/SVDDragunov20260922/Accessories20260923/Meshes/SM_SVD_suppressor",
    "HK416_suppressor": "/Game/Weapons/HK416/Reworked20260930/Attachments/SM_HK416_suppressor",
    "HK416_multi_caliber_suppressor": "/Game/Weapons/CommonHK41620260930/Meshes/SM_HK416_multi_caliber_suppressor",
    "Sniper_heavy_suppressor": "/Game/Weapons/SniperSuppressor20261019/SM_SniperHeavySuppressor",
    "Shotgun_suppressor": "/Game/Weapons/CommonShotgun/Suppressor20261015/Meshes/SM_ShotgunSuppressor",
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
    mats = [str(m.material_slot_name) for m in sm.static_materials]
    socks = {}
    for sname in ("Muzzle", "AimGuide"):
        s = sm.find_socket(sname)
        if s:
            loc = s.get_editor_property("relative_location")
            socks[sname] = [round(loc.x, 4), round(loc.y, 4), round(loc.z, 4)]
    fn = FBX / f"{k}.fbx"
    exp = export_fbx(sm, fn)
    rep[k] = {"asset": path, "min_cm": mn, "max_cm": mx, "size_cm": sz, "mats": mats, "sockets": socks, "fbx": str(fn) if exp else None}
    u.log(f"SUP_AUDIT {k:32s} min={mn} max={mx} size={sz} mats={mats} socks={socks}")

(OUT / "legacy_suppressors_audit.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
u.log("SUP_AUDIT_DONE")
