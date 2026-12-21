"""Analyze exact per-slot bounds, reticle aim centers, scale factors, orientations,
and baked weapon-specific adapter mounts across all 20 exported legacy panoramic_red_dot FBXs.
"""
import bpy, json, numpy as np
from pathlib import Path

d = Path('D:/FPS3D/FPSGAME/Work/PanoramicRedDot_20261220/Model_R2/LegacyExports')
audit = json.loads((d / 'legacy_optic_audit.json').read_text(encoding='utf-8'))
detail = {}
for key, info in audit.items():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(d / info['fbx']))
    ob = next(o for o in bpy.data.objects if o.type == 'MESH')
    me = ob.data
    M = ob.matrix_world
    slots = {}
    for idx, ms in enumerate(ob.material_slots):
        polys = [p for p in me.polygons if p.material_index == idx]
        if not polys:
            continue
        pts = np.array([M @ me.vertices[vi].co for p in polys for vi in p.vertices]) * 1000.0
        nrms = np.array([(M.to_3x3() @ p.normal).normalized() for p in polys])
        slots[ms.name] = {
            'polys': len(polys),
            'min_mm': np.round(pts.min(0), 2).tolist(),
            'max_mm': np.round(pts.max(0), 2).tolist(),
            'ctr_mm': np.round(pts.mean(0), 2).tolist(),
            'size_mm': np.round(pts.max(0) - pts.min(0), 2).tolist(),
            'avg_nrm': np.round(nrms.mean(0), 3).tolist(),
        }
    detail[key] = {'path': info['path'], 'slots': slots, 'sockets': info['sockets']}
    g = next((v for k, v in slots.items() if 'glass' in k.lower() or k.endswith('_0')), None)
    r = next((v for k, v in slots.items() if 'reticle' in k.lower() or k.endswith('_1')), None)
    b = next((v for k, v in slots.items() if 'body' in k.lower() or 'optic_panoramic' in k.lower() or k.endswith('_2')), None)
    ext = [(k, v['size_mm'], v['min_mm'], v['max_mm']) for k, v in slots.items() if v not in (g, r, b)]
    bstr = f"{b['min_mm']}..{b['max_mm']}" if b else 'None'
    rstr = f"{r['ctr_mm']}" if r else 'None'
    gstr = f"{g['avg_nrm']}" if g else 'None'
    print(f'{key:14s} | Body={bstr:44s} | Ret={rstr:24s} | GlsN={gstr:20s} | Extra={ext}', flush=True)

(d / 'legacy_optic_slots.json').write_text(json.dumps(detail, indent=2), encoding='utf-8')
print('ANALYZE_DONE', flush=True)
