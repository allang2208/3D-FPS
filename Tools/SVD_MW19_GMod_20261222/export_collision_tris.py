"""Export exact 3D mesh vertices & triangles of SVD_MagA (10rd), SVD_ExtMagA (20rd), and WPN_root
from SVD_Body_Master.blend into Work/SVD_MW19_GMod_20261222/svd_collision_tris.npz for watertight SDF optimization."""
from pathlib import Path
import bpy, bmesh
import numpy as np

WORK = Path(r'D:/FPS3D/FPSGAME/Work/SVD_MW19_GMod_20261222')
bpy.ops.wm.open_mainfile(filepath=str(WORK / 'Model/SVD_Body_Master.blend'), load_ui=False)

out = {}
for name in ('WPN_root', 'SVD_MagA', 'SVD_ExtMagA'):
    o = bpy.data.objects[name]
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.verts.ensure_lookup_table()
    verts = np.array([tuple(v.co) for v in bm.verts], dtype='f4')
    tris = np.array([[v.index for v in f.verts] for f in bm.faces], dtype='i4')
    bm.free()
    out[f'{name}_v'] = verts
    out[f'{name}_t'] = tris
    print(f'{name:14s}: verts={len(verts):6d} tris={len(tris):6d} min={np.round(verts.min(0),2).tolist()} max={np.round(verts.max(0),2).tolist()}')

np.savez_compressed(WORK / 'svd_collision_tris.npz', **out)
print('EXPORT_TRIS_OK')
