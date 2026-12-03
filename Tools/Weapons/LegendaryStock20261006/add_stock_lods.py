"""Generate 4-level auto LODs (100% / 35% / 12% / 4%) on the 9 fitted Legendary Stock V5
static meshes + master assembly mesh without altering LOD0 geometry, materials, HK416 bindings,
bounding boxes, or metadata tags. Saves pre-LOD backups to F:/FPSGAMEData/ArtProduction/."""
import json
import shutil
from pathlib import Path
import unreal as u

P = Path(__file__).resolve().parents[3]
O = P / 'SourceAssets/LegendaryStock20261006'
I = O / 'Integration'
R = O / 'RefinementV5'
D = '/Game/Weapons/LegendaryStock20261006'
BACKUP_DIR = Path(r'F:/FPSGAMEData/ArtProduction/LegendaryStock20261006/BeforeLODs_20261203')
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

fit = json.loads((I / 'fitted-models.json').read_text(encoding='utf-8'))
targets = [D + '/Models/SM_TacticalStock_Assembly'] + [v['asset'] for v in fit['models'].values()]

# Backup raw .uasset files on disk before saving modified LODs.
content_root = P / 'Content'
for asset_path in targets:
    rel = asset_path.replace('/Game/', '', 1) + '.uasset'
    src = content_root / rel
    dst = BACKUP_DIR / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.exists() and not dst.exists():
        shutil.copy2(src, dst)

SM = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
E = u.EditorAssetLibrary

LOD_SPEC = (
    (1.00, 1.00),
    (0.35, 0.30),
    (0.12, 0.12),
    (0.04, 0.04),
)

report = {
    'backup_dir': str(BACKUP_DIR),
    'lod_spec': [{'lod': idx, 'percent_triangles': p, 'screen_size': s} for idx, (p, s) in enumerate(LOD_SPEC)],
    'meshes': {},
}

for asset_path in targets:
    mesh = u.load_asset(asset_path)
    if mesh is None:
        raise RuntimeError(f'Missing static mesh asset: {asset_path}')
    before_lods = int(SM.get_lod_count(mesh))
    before_tris = [int(mesh.get_num_triangles(i)) for i in range(before_lods)]
    before_mats = [str(s.material_slot_name) for s in list(mesh.static_materials)]

    red = u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size = False
    red.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=frac, screen_size=sz)
        for frac, sz in LOD_SPEC
    ]
    new_lods = int(SM.set_lods(mesh, red))
    if new_lods != len(LOD_SPEC):
        raise RuntimeError(f'Expected {len(LOD_SPEC)} LODs for {asset_path}, got {new_lods}')

    if not u.EditorLoadingAndSavingUtils.save_packages([mesh.get_outermost()], False):
        raise RuntimeError(f'Failed to save LOD-updated mesh: {asset_path}')

    after_tris = [int(mesh.get_num_triangles(i)) for i in range(new_lods)]
    after_mats = [str(s.material_slot_name) for s in list(mesh.static_materials)]
    if after_mats != before_mats:
        raise RuntimeError(f'Material slots changed unexpectedly on {asset_path}: {before_mats} -> {after_mats}')

    name = asset_path.rsplit('/', 1)[-1]
    report['meshes'][name] = {
        'asset': asset_path,
        'before_lods': before_lods,
        'before_tris': before_tris,
        'after_lods': new_lods,
        'after_tris': after_tris,
        'material_slots': len(after_mats),
    }
    print(f'STOCK_LOD_SAVED {name}: lods={before_lods}->{new_lods} tris={after_tris}', flush=True)

receipt_path = R / 'lod-update-receipt.json'
receipt_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print('STOCK_LODS_ALL_DONE ' + json.dumps({'count': len(report['meshes']), 'receipt': str(receipt_path)}), flush=True)
