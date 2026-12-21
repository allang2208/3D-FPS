"""Export canonical M4 legacy VerticalForegrip & TacticalVerticalForegrip OBJs from UE 5.8 for exact 1:1 envelope audit."""
import json
from pathlib import Path
import unreal

WORK = Path(r'D:\FPS3D\FPSGAME\Work\VerticalGrips_20261220\Audit')
WORK.mkdir(parents=True, exist_ok=True)

ASSETS = {
    'VG_M4':  '/Game/Weapons/M4VerticalGripCompact75/SM_VerticalForegrip',
    'TVG_M4': '/Game/Weapons/TacticalVerticalForegrip20260919/M4/SM_TacticalVerticalForegrip',
}

report = {}
for key, path in ASSETS.items():
    sm = unreal.load_asset(path)
    if not sm:
        unreal.log_error(f'MISSING: {key} -> {path}')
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
    report[key] = {'path': path, 'ok': bool(ok), 'min_cm': mn, 'max_cm': mx, 'size_cm': sz, 'sections': sm.get_num_sections(0)}
    unreal.log(f'VG_EXPORT {key:8s} | ok={ok} | min={mn} max={mx} size={sz} sections={sm.get_num_sections(0)}')

(WORK / 'legacy_vg_manifest.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
unreal.log('VG_EXPORT_DONE')
