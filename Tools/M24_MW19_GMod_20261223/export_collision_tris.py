"""Export triangulated collision surfaces from M24_Body_Master.blend into `Work/M24_MW19_GMod_20261223/m24_collision.npz`
for exact watertight 2D/3D SDF contact solving (idle grip, bolt knob, 5-rd & 10-rd mags, factory & CarbonSpine stocks)."""
from pathlib import Path
import bpy
import numpy as np

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
BODY_BLEND = WORK / 'Model/M24_Body_Master.blend'


def extract_tris(obj):
    me = obj.data
    me.calc_loop_triangles()
    v = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get('co', v)
    v = v.reshape(-1, 3)
    t = np.empty(len(me.loop_triangles) * 3, dtype=np.int32)
    me.loop_triangles.foreach_get('vertices', t)
    t = t.reshape(-1, 3)
    return v, t


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BODY_BLEND), load_ui=False)
    out = {}
    for name in (
        'WPN_root', 'M24_FactoryStock', 'M24_CarbonStock',
        'M24_BoltCarrier', 'M24_BoltHandle', 'M24_Trigger',
        'M24_MagA', 'M24_ExtMagA',
    ):
        o = bpy.data.objects.get(name)
        if o is None:
            print(f'WARN missing object {name}')
            continue
        v, t = extract_tris(o)
        out[f'{name}_v'] = v
        out[f'{name}_t'] = t
        print(f'EXPORT {name:18s} verts={len(v):6d} tris={len(t):6d} min={np.round(v.min(0),2).tolist()} max={np.round(v.max(0),2).tolist()}')
    out_p = WORK / 'm24_collision.npz'
    np.savez_compressed(out_p, **out)
    print(f'COLLISION_EXPORT_OK -> {out_p}')


if __name__ == '__main__':
    main()
