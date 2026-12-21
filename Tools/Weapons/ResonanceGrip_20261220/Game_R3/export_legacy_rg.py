"""Export all 19 active legacy FourFingerR2 + M16_R3 angled_foregrip UStaticMesh assets to OBJ + JSON bounds."""
import json
from pathlib import Path
import unreal

WORK = Path(r'D:\FPS3D\FPSGAME\Work\ResonanceGrip_20261220\Game_R3\LegacyOBJ')
WORK.mkdir(parents=True, exist_ok=True)

ASSETS = {
    'M4':         '/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_m4a1_0_angled',
    'AKM':        '/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_akm_0_angled',
    'QBZ191':     '/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_qbz191_0_angled',
    'RSH12':      '/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_rsh12_0_angled',
    'ASH12':      '/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_ash12_0_angled',
    'ASH12_G1':   '/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_ash12_1_angled',
    'ASH12_G2':   '/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_ash12_2_angled',
    'M16_R3_0':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/M16A2/SM_M16_R3_0_angled',
    'M16_R3_1':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/M16A2/SM_M16_R3_1_angled',
    'M16_R3_2':   '/Game/Weapons/TacticalDevices20260913/DirectFit20261219/M16A2/SM_M16_R3_2_angled',
    'A762':       '/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_a762_0_angled',
    'SVD':        '/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_svd_0_angled',
    'M249':       '/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_m249_0_angled',
    'PKM':        '/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_pkm_lowpoly_0_angled',
    'LMG201':     '/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_lmg201_0_angled',
    'HK416':      '/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_hk416_0_angled',
    'Super90':    '/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_super90_0_angled',
    'M870':       '/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_m870_0_angled',
    'Saiga12K':   '/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_saiga12k_0_angled',
}

report = {}
for key, path in ASSETS.items():
    sm = unreal.load_asset(path)
    if not sm:
        unreal.log_error(f'MISSING_RG: {key} -> {path}')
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
    unreal.log(f'EXPORT_RG {key:10s} | ok={ok} | min={mn} max={mx} size={sz}')

(WORK / 'legacy_manifest.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
unreal.log('EXPORT_LEGACY_RG_DONE')
