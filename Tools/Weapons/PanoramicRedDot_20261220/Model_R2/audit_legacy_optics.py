"""Read-only UE 5.8 audit & FBX export of all 20 active legacy panoramic_red_dot StaticMeshes
covering all 21 weapons (16 long guns + 5 pistols), plus exact sockets, bounds, and material slots.
"""
import json, os
from pathlib import Path
import unreal as u

out_dir = Path(os.environ['RD01_LEGACY_OUT']).resolve()
out_dir.mkdir(parents=True, exist_ok=True)

ASSETS = {
    'M4_SVCh':       '/Game/Weapons/AttachmentFinish20260913/M4/Meshes/SM_PanoramicRedDot',
    'AKM':           '/Game/Weapons/AKMIntegration/SovietFab/OpticSteel/SM_PanoramicRedDot',
    'HK416':         '/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_panoramic_red_dot',
    'QBZ191':        '/Game/Weapons/QBZ191/Attachments20260913/SM_QBZ191_panoramic_red_dot',
    'M16A2':         '/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_panoramic_red_dot',
    'ASH12':         '/Game/Weapons/ASH12/UniversalAttachments20260919/Meshes/SM_ASH12_panoramic_red_dot',
    'A762':          '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_panoramic_red_dot',
    'SVD':           '/Game/Weapons/SVDDragunov20260922/Accessories20260923/Meshes/SM_SVD_panoramic_red_dot',
    'PKM':           '/Game/Weapons/PKMLowpoly20260922/Accessories14/Meshes/SM_PKM_panoramic_red_dot',
    'LMG201':        '/Game/Weapons/LMG201/Production20260927/Attachments/SM_LMG201_panoramic_red_dot',
    'M249':          '/Game/Weapons/M249/CommonOptics20261108/SM_M249_panoramic_red_dot',
    'M24':           '/Game/Weapons/M24/CommonOptics20261028/Meshes/SM_M24_panoramic_red_dot',
    'Saiga12K':      '/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_panoramic_red_dot',
    'Super90':       '/Game/Weapons/Super90/Optics20261007/Meshes/SM_Super90_panoramic_red_dot',
    'M870':          '/Game/Weapons/M870/Optics20261016/Meshes/SM_M870_panoramic_red_dot',
    'M1911':         '/Game/Weapons/M1911/SculptedMount20260913/Meshes/SM_M1911_panoramic_red_dot',
    'G18':           '/Game/Weapons/G18/Integrated20260929/Attachments/SM_G18_panoramic_red_dot',
    'PitViper2011':  '/Game/Weapons/PitViper2011/Attachments20261002/SM_PitViper2011_panoramic_red_dot',
    'DanWesson715':  '/Game/Weapons/DanWesson715/Chrome20260914/Attachments/Meshes/SM_DW715_panoramic_red_dot',
    'RSH12':         '/Game/Weapons/RSH12/Optics20261004/Meshes/SM_RSH12_panoramic_red_dot',
}

report = {}
fbx_opt = u.FbxExportOption()
fbx_opt.ascii = False
fbx_opt.level_of_detail = False
fbx_opt.collision = False
fbx_opt.vertex_color = False

for key, path in ASSETS.items():
    sm = u.load_asset(path)
    if not sm:
        u.log_error(f'MISSING_OPTIC {key}: {path}')
        report[key] = {'path': path, 'missing': True}
        continue
    bb = sm.get_bounding_box()
    mats = [str(m.material_slot_name) for m in sm.static_materials]
    sockets = {}
    for sn in ('SightRear', 'SightFront', 'AimCenter', 'TopSightRear', 'Reticle', 'OpticCenter', 'Emitter', 'AimGuide', 'RailSeat', 'Mount'):
        s = sm.find_socket(sn)
        if not s:
            continue
        loc = s.relative_location
        rot = s.relative_rotation
        sockets[sn] = {
            'location_cm': [round(float(loc.x), 5), round(float(loc.y), 5), round(float(loc.z), 5)],
            'rotation_deg': [round(float(rot.pitch), 4), round(float(rot.yaw), 4), round(float(rot.roll), 4)],
        }
    out_fbx = out_dir / f'{key}.fbx'
    task = u.AssetExportTask()
    task.object = sm
    task.filename = str(out_fbx)
    task.automated = True
    task.prompt = False
    task.options = fbx_opt
    ok = u.Exporter.run_asset_export_task(task)
    report[key] = {
        'path': path,
        'exported': bool(ok and out_fbx.is_file()),
        'fbx': out_fbx.name,
        'min_cm': [round(float(bb.min.x), 4), round(float(bb.min.y), 4), round(float(bb.min.z), 4)],
        'max_cm': [round(float(bb.max.x), 4), round(float(bb.max.y), 4), round(float(bb.max.z), 4)],
        'size_cm': [round(float(bb.max.x - bb.min.x), 4), round(float(bb.max.y - bb.min.y), 4), round(float(bb.max.z - bb.min.z), 4)],
        'slots': mats,
        'sockets': sockets,
    }
    u.log(f'AUDITED {key:14s} size_cm={report[key]["size_cm"]} slots={mats} sockets={list(sockets.keys())}')

(out_dir / 'legacy_optic_audit.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
u.log(f'LEGACY_OPTIC_AUDIT_DONE count={len(report)}')
