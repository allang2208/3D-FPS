"""Read-only UE 5.8 audit of all 14 target weapons' legacy muzzle brakes & reference muzzle mounts.
Exports legacy StaticMesh FBXs and prints exact UE bounds, sockets, and ref-skeleton muzzle bone poses
to D:/FPS3D/FPSGAME/Work/MuzzleBrakes_20261220/Audit/legacy_muzzles_audit.json.
"""
import json
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"D:/FPS3D/FPSGAME/Work/MuzzleBrakes_20261220/Audit")
FBX_DIR = OUT_DIR / "LegacyFBX"
FBX_DIR.mkdir(parents=True, exist_ok=True)

LEGACY_MESHES = {
    # Rifles
    "M4_brake": "/Game/Weapons/M4MuzzlesV1/SM_M4_brake",
    "M4_titanium_brake": "/Game/Weapons/M4MuzzlesV1/SM_M4_titanium_brake",
    "AKM_brake": "/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_brake",
    "AKM_titanium_brake": "/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_titanium_brake",
    "QBZ191_brake": "/Game/Weapons/QBZ191/Attachments20260913/SM_QBZ191_brake",
    "QBZ191_titanium_brake": "/Game/Weapons/QBZ191/Attachments20260913/SM_QBZ191_titanium_brake",
    "M16_brake": "/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_brake",
    "M16_titanium_brake": "/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_titanium_brake",
    "A762_brake": "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_brake",
    "A762_titanium_brake": "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_titanium_brake",
    "HK416_brake": "/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_brake",
    "HK416_tactical_suppressor": "/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_tactical_suppressor",
    "ASH12_tactical_brake": "/Game/Weapons/ASH12/TacticalBrake20260920/SM_ASH12_TacticalBrake",
    "ASH12_multi_caliber_suppressor": "/Game/Weapons/CommonHK41620260930/Meshes/SM_Common_multi_caliber_suppressor",
    # Pistols
    "M1911_brake": "/Game/Weapons/M1911/MuzzleRedDot20260913/Meshes/SM_M1911_brake",
    "G18_brake": "/Game/Weapons/G18/Integrated20260929/Attachments/SM_G18_brake",
    "PitViper2011_brake": "/Game/Weapons/PitViper2011/Attachments20261002/SM_PitViper2011_brake",
    "PitViper2011_si_comp": "/Game/Weapons/PitViper2011/SICompensator20261002/Meshes/SM_PitViper2011_SICompensator",
    # Snipers
    "SVD_brake": "/Game/Weapons/SVDDragunov20260922/Accessories20260923/Meshes/SM_SVD_brake",
    "SVD_titanium_brake": "/Game/Weapons/SVDDragunov20260922/Accessories20260923/Meshes/SM_SVD_titanium_brake",
    "M24_factory_suppressor": "/Game/Weapons/M24/Surface20261027/SM_M24_m24_factory_suppressor",
    "M24_sniper_zhiming": "/Game/Weapons/SniperZhiming/SM_SniperZhiming",
    # S12K
    "S12K_choke": "/Game/Weapons/CommonShotgun/Choke20261015/Meshes/SM_ShotgunChoke_Box01",
    "S12K_birdcage": "/Game/Weapons/CommonShotgun/Birdcage20261015/Meshes/SM_ShotgunBirdcage",
}

WEAPON_SKELETAL = {
    "M4A1": "/Game/Weapons/M4A1_MW19/R1/SK_M4A1_Manny",
    "M4A1_FrostArcane": "/Game/Weapons/M4/FrostArcane_20261213/SK_M4_FrostArcane",
    "AKM": "/Game/Weapons/AKM_MW19_R1/SK_AKM_Manny",
    "QBZ191": "/Game/Weapons/QBZ191/RearGrip20260913/SK_QBZ191_Manny",
    "QBZ191_Obsidian": "/Game/Weapons/QBZ191/Obsidian20261216/SK_QBZ191_Obsidian_Manny",
    "QBZ191_Argent": "/Game/Weapons/QBZ191/Argent20261217/SK_QBZ191_Argent_Manny",
    "M16A2": "/Game/Weapons/M16A2/MW19_R1/SK_M16A2_Manny",
    "M16A2_AstralOrrery": "/Game/Weapons/M16A2/AstralOrrery_20261215/SK_M16_AstralOrrery_Manny",
    "A762": "/Game/Weapons/A762/Integrated20260920/SK_A762_Manny",
    "HK416": "/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny",
    "HK416_HeavyHydraulic": "/Game/Weapons/HK416/HeavyHydraulic_20261214/SK_HK416_HeavyHydraulic_Manny",
    "ASH12": "/Game/Weapons/ASH12/Surface20260919/SK_ASH12_Surface",
    "M1911": "/Game/Weapons/M1911/ReloadReady20260913/SK_M1911_Manny",
    "G18": "/Game/Weapons/G18/X13_R2_20261218/Single/SK_G18_Manny",
    "PitViper2011": "/Game/Weapons/PitViper2011/Integrated20261002/Single/SK_PitViper2011_Manny",
    "SVD": "/Game/Weapons/SVDDragunov20260922/Complete20260923/SK_SVD_Manny",
    "SVCh": "/Game/Weapons/SVCH/Replacement20261018/RealSights20261019/SK_SVCH_RealFoldingSights",
    "M24": "/Game/Weapons/M24/Surface20261027/SK_M24_Manny",
    "Saiga12K": "/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny",
}

def export_fbx(obj, dst_path):
    task = u.AssetExportTask()
    task.object = obj
    task.filename = str(dst_path)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    opt = u.FbxExportOption()
    opt.vertex_color = False
    opt.level_of_detail = False
    opt.collision = False
    task.options = opt
    return bool(u.Exporter.run_asset_export_task(task))

report = {"static_meshes": {}, "skeletal_meshes": {}}

for key, path in LEGACY_MESHES.items():
    sm = u.load_asset(path)
    if not sm:
        report["static_meshes"][key] = {"missing": path}
        u.log_warning(f"MISSING_SM {key} -> {path}")
        continue
    bb = sm.get_bounding_box()
    mn = [round(bb.min.x, 4), round(bb.min.y, 4), round(bb.min.z, 4)]
    mx = [round(bb.max.x, 4), round(bb.max.y, 4), round(bb.max.z, 4)]
    sz = [round(mx[i] - mn[i], 4) for i in range(3)]
    socks = {}
    for sname in ("Muzzle", "AimGuide", "MuzzleFlash", "Outlet", "Rear"):
        s = sm.find_socket(sname)
        if s:
            loc = s.get_editor_property("relative_location")
            rot = s.get_editor_property("relative_rotation")
            socks[sname] = {
                "loc": [round(loc.x, 4), round(loc.y, 4), round(loc.z, 4)],
                "rot": [round(rot.pitch, 3), round(rot.yaw, 3), round(rot.roll, 3)],
            }
    mats = [str(m.material_slot_name) for m in sm.static_materials]
    fbx_out = FBX_DIR / f"{key}.fbx"
    exported = export_fbx(sm, fbx_out)
    report["static_meshes"][key] = {
        "asset": path,
        "min_cm": mn,
        "max_cm": mx,
        "size_cm": sz,
        "sockets": socks,
        "materials": mats,
        "fbx": str(fbx_out) if exported else None,
    }
    u.log(f"AUDIT_SM {key:28s} min={mn} max={mx} size={sz} socks={list(socks.keys())} mats={mats}")

# Check skeletal mesh presence (don't fail if any path differs; we'll verify exact paths in C++)
for key, path in WEAPON_SKELETAL.items():
    sk = u.load_asset(path)
    if not sk:
        report["skeletal_meshes"][key] = {"missing": path}
        continue
    socks = []
    for i in range(sk.num_sockets()):
        s = sk.get_socket_by_index(i)
        loc = s.relative_location
        socks.append({"name": str(s.socket_name), "bone": str(s.bone_name), "loc": [round(loc.x, 4), round(loc.y, 4), round(loc.z, 4)]})
    report["skeletal_meshes"][key] = {"asset": path, "sockets": socks}

out_json = OUT_DIR / "legacy_muzzles_audit.json"
out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
u.log(f"AUDIT_DONE -> {out_json}")
