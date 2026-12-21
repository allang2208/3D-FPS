"""Export all 20 active legacy canted foregrip UStaticMesh assets to OBJ + JSON bounds for exact 1:1 fitting."""
import json
from pathlib import Path
import unreal

WORK = Path(r'D:\FPS3D\FPSGAME\Work\CantedGrip_20261220\Game_R3\LegacyOBJ')
WORK.mkdir(parents=True, exist_ok=True)

ASSETS = {
    'M4':         '/Game/Weapons/M4CantedForegrip/SM_CantedForegrip',
    'AKM':        '/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_canted_CompactMount',
    'AKM_BF':     '/Game/Weapons/AKMBlackFalcon/R5/Grips/SM_AKM_BF_canted',
    'QBZ191':     '/Game/Weapons/QBZ191/Attachments20260913/SM_QBZ191_canted',
    'HK416':      '/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_canted',
    'A762':       '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_canted',
    'ASH12':      '/Game/Weapons/ASH12/UniversalAttachments20260919/Meshes/SM_ASH12_canted',
    'ASH12_G1':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/ASH12/SM_ASH12_G1_canted',
    'ASH12_G2':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/ASH12/SM_ASH12_G2_canted',
    'M16_R3_0':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/M16A2/SM_M16_R3_0_canted',
    'M16_R3_1':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/M16A2/SM_M16_R3_1_canted',
    'M16_R3_2':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/M16A2/SM_M16_R3_2_canted',
    'SVD':        '/Game/Weapons/SVDDragunov20260922/Accessories20260923/Meshes/SM_SVD_canted',
    'M249':       '/Game/Weapons/M249/CommonParts20261108/Meshes/SM_M249_canted',
    'PKM':        '/Game/Weapons/PKMLowpoly20260922/Accessories14/Meshes/SM_PKM_canted',
    'LMG201':     '/Game/Weapons/LMG201/Accessories22/Meshes/SM_LMG201_canted',
    'Super90':    '/Game/Weapons/Super90/Foregrips20261007/Meshes/SM_Super90_canted',
    'M870':       '/Game/Weapons/M870/CommonFurniture20261016/Meshes/SM_M870_canted',
    'Saiga12K':   '/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_canted',
    'RSH12':      '/Game/Weapons/RSH12/Foregrips20261004/Meshes/SM_RSH12_canted',
}

report = {}
for key, path in ASSETS.items():
    sm = unreal.load_asset(path)
    if not sm:
        unreal.log_error(f'MISSING_CANTED: {key} -> {path}')
        report[key] = {'path': path, 'exists': False}
        continue
    bb = sm.get_bounding_box()
    mn = [round(bb.min.x, 4), round(bb.min.y, 4), round(bb.min.z, 4)]
    mx = [round(bb.max.x, 4), round(bb.max.y, 4), round(bb.max.z, 4)]
    sz = [round(mx[i] - mn[i], 4) for i in range(3)]
    out_obj = WORK / f'legacy_{key}.obj'
    task = unreal.AssetExportTask()
    task.object = sm
    task.filename = str(out_obj)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    task.exporter = unreal.StaticMeshExporterOBJ()
    ok = unreal.Exporter.run_asset_export_task(task)
    report[key] = {
        'path': path, 'exists': True, 'exported': bool(ok),
        'min_cm': mn, 'max_cm': mx, 'size_cm': sz,
        'mats': sm.get_num_sections(0),
    }
    unreal.log(f'EXPORT_LEG {key:10s} | ok={ok} | min={mn} max={mx} size={sz}')

(WORK / 'legacy_manifest.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
unreal.log('EXPORT_LEGACY_CANTED_DONE')
