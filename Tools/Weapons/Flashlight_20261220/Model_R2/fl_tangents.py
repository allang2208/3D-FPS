"""FL-01 Model R2 | Step 2b: Compute exact Blender MikkTSpace tangent frames for Low-Poly LOD0.
Run in Blender 5.1 background:
  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
    --python Tools/Weapons/Flashlight_20261220/Model_R2/fl_tangents.py -- <dst-dir> <work-dir>
"""
from pathlib import Path
import sys, bpy, numpy as np

sys.dont_write_bytecode = True

def new_mesh(label, p, f, n, uv, mat_slots=None):
    me = bpy.data.meshes.new(label)
    me.from_pydata(p.tolist(), [], f.tolist()); me.update()
    layer = me.uv_layers.new(name='UV0_PBR')
    layer.data.foreach_set('uv', np.ascontiguousarray(uv, dtype='f').ravel())
    me.polygons.foreach_set('use_smooth', np.ones(len(f), dtype=bool))
    if mat_slots is not None:
        me.polygons.foreach_set('material_index', np.ascontiguousarray(mat_slots, dtype='i'))
    me.normals_split_custom_set(n.reshape(-1, 3).tolist())
    me.update()
    return me

if __name__ == '__main__':
    dst, work = (Path(p).resolve() for p in sys.argv[sys.argv.index('--') + 1:][:2])
    d = np.load(work / 'low.npz')
    uv = np.load(work / 'uv.npy')
    me = new_mesh('FL_01_Mikk', d['p'], d['f'], d['n'], uv)
    me.calc_tangents(uvmap='UV0_PBR')

    def get(attr, k):
        arr = np.empty(k * len(me.loops), dtype='f')
        me.loops.foreach_get(attr, arr)
        return arr.reshape(-1, 3, k)

    np.savez(work / 'mikk.npz', n=get('normal', 3), t=get('tangent', 3), s=get('bitangent_sign', 1))
    print('FL01_MIKK_DONE', len(me.loops), flush=True)
