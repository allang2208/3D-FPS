"""Export all 40 active legacy vertical & tactical_vertical foregrip UStaticMesh assets (20x2) to OBJ + JSON bounds."""
import json
from pathlib import Path
import unreal

WORK = Path(r'D:\FPS3D\FPSGAME\Work\VerticalGrips_20261220\Game_R3\LegacyOBJ')
WORK.mkdir(parents=True, exist_ok=True)

ASSETS = {
    'vertical': {
        'M4':         '/Game/Weapons/M4VerticalGripCompact75/SM_VerticalForegrip',
        'AKM':        '/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_vertical',
        'AKM_BF':     '/Game/Weapons/AKMBlackFalcon/R5/Grips/SM_AKM_BF_vertical',
        'QBZ191':     '/Game/Weapons/QBZ191/Attachments20260913/SM_QBZ191_vertical',
        'HK416':      '/Game/Weapons/HK416/Reworked20260930/Attachments/SM_HK416_vertical',
        'A762':       '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_vertical',
        'ASH12':      '/Game/Weapons/ASH12/UniversalAttachments20260919/Meshes/SM_ASH12_vertical',
        'ASH12_G1':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/ASH12/SM_ASH12_G1_vertical',
        'ASH12_G2':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/ASH12/SM_ASH12_G2_vertical',
        'M16_R3_0':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/M16A2/SM_M16_R3_0_vertical',
        'M16_R3_1':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/M16A2/SM_M16_R3_1_vertical',
        'M16_R3_2':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/M16A2/SM_M16_R3_2_vertical',
        'SVD':        '/Game/Weapons/SVDDragunov20260922/Accessories20260923/Meshes/SM_SVD_vertical',
        'M249':       '/Game/Weapons/M249/CommonParts20261108/Meshes/SM_M249_vertical',
        'PKM':        '/Game/Weapons/PKMLowpoly20260922/Accessories14/Meshes/SM_PKM_vertical',
        'LMG201':     '/Game/Weapons/LMG201/Accessories22/Meshes/SM_LMG201_vertical',
        'Super90':    '/Game/Weapons/Super90/Foregrips20261007/Meshes/SM_Super90_vertical',
        'M870':       '/Game/Weapons/M870/CommonFurniture20261016/Meshes/SM_M870_vertical',
        'Saiga12K':   '/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_vertical',
        'RSH12':      '/Game/Weapons/RSH12/Foregrips20261004/Meshes/SM_RSH12_vertical',
    },
    'tactical_vertical': {
        'M4':         '/Game/Weapons/TacticalVerticalForegrip20260919/M4/SM_TacticalVerticalForegrip',
        'AKM':        '/Game/Weapons/TacticalVerticalForegrip20260919/AKM/SM_TacticalVerticalForegrip',
        'AKM_BF':     '/Game/Weapons/AKMBlackFalcon/R5/Grips/SM_AKM_BF_tactical_vertical',
        'QBZ191':     '/Game/Weapons/TacticalVerticalForegrip20260919/QBZ191/SM_TacticalVerticalForegrip',
        'HK416':      '/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_tactical_vertical',
        'A762':       '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_tactical_vertical',
        'ASH12':      '/Game/Weapons/TacticalVerticalForegrip20260919/ASH12/SM_TacticalVerticalForegrip',
        'ASH12_G1':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/ASH12/SM_ASH12_G1_tactical_vertical',
        'ASH12_G2':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/ASH12/SM_ASH12_G2_tactical_vertical',
        'M16_R3_0':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/M16A2/SM_M16_R3_0_tactical_vertical',
        'M16_R3_1':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/M16A2/SM_M16_R3_1_tactical_vertical',
        'M16_R3_2':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/M16A2/SM_M16_R3_2_tactical_vertical',
        'SVD':        '/Game/Weapons/SVDDragunov20260922/Accessories20260923/Meshes/SM_SVD_tactical_vertical',
        'M249':       '/Game/Weapons/M249/CommonParts20261108/Meshes/SM_M249_tactical_vertical',
        'PKM':        '/Game/Weapons/PKMLowpoly20260922/Accessories14/Meshes/SM_PKM_tactical_vertical',
        'LMG201':     '/Game/Weapons/LMG201/Accessories22/Meshes/SM_LMG201_tactical_vertical',
        'Super90':    '/Game/Weapons/Super90/Foregrips20261007/Meshes/SM_Super90_tactical_vertical',
        'M870':       '/Game/Weapons/M870/CommonFurniture20261016/Meshes/SM_M870_tactical_vertical',
        'Saiga12K':   '/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_tactical_vertical',
        'RSH12':      '/Game/Weapons/RSH12/Foregrips20261004/Meshes/SM_RSH12_tactical_vertical',
    },
}

report = {}
for kind, table in ASSETS.items():
    report[kind] = {}
    for key, path in table.items():
        sm = unreal.load_asset(path)
        if not sm:
            unreal.log_error(f'MISSING_VG: {kind}/{key} -> {path}')
            report[kind][key] = {'path': path, 'exists': False}
            continue
        bb = sm.get_bounding_box()
        mn = [round(bb.min.x, 4), round(bb.min.y, 4), round(bb.min.z, 4)]
        mx = [round(bb.max.x, 4), round(bb.max.y, 4), round(bb.max.z, 4)]
        sz = [round(mx[i] - mn[i], 4) for i in range(3)]
        out_obj = WORK / f'legacy_{kind}_{key}.obj'
        task = unreal.AssetExportTask()
        task.object = sm
        task.filename = str(out_obj)
        task.automated = True
        task.prompt = False
        task.replace_identical = True
        task.exporter = unreal.StaticMeshExporterOBJ()
        ok = unreal.Exporter.run_asset_export_task(task)
        report[kind][key] = {
            'path': path, 'exists': True, 'exported': bool(ok),
            'min_cm': mn, 'max_cm': mx, 'size_cm': sz,
            'mats': sm.get_num_sections(0),
        }
        unreal.log(f'EXPORT_VG {kind:17s} {key:10s} | ok={ok} | min={mn} max={mx} size={sz}')

(WORK / 'legacy_manifest.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
unreal.log('EXPORT_LEGACY_VERTICAL_DONE')
