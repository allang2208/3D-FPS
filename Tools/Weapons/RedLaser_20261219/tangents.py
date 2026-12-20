"""Triangulate once. The bake and all fitted exports share Blender's split normals and MikkTSpace layout."""
from pathlib import Path
import sys,bpy,numpy as np
def new_mesh(label,p,f,n,uv):
    me=bpy.data.meshes.new(label)
    me.from_pydata(p.tolist(),[],f.tolist());me.update()
    layer=me.uv_layers.new(name='UV0_PBR')
    layer.data.foreach_set('uv',np.ascontiguousarray(uv,dtype='f').ravel())
    me.polygons.foreach_set('use_smooth',np.ones(len(f),dtype=bool))
    me.normals_split_custom_set(n.reshape(-1,3).tolist());me.update()
    return me
if __name__=='__main__':
    dst,tmp=[Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:][:2]]
    d=np.load(tmp/'low.npz')
    me=new_mesh('RL_01',d['p'],d['f'],d['n'],np.load(tmp/'uv.npy'))
    me.calc_tangents(uvmap='UV0_PBR')
    def get(attr,n):
        values=np.empty(n*len(me.loops),'f');me.loops.foreach_get(attr,values)
        return values.reshape(-1,3,n)
    np.savez(tmp/'mikk.npz',n=get('normal',3),t=get('tangent',3),s=get('bitangent_sign',1))
