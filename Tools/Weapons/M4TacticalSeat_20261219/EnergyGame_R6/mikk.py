import sys,json,bpy,numpy as np
from pathlib import Path
dst,tmp=map(lambda p:Path(p).resolve(),sys.argv[sys.argv.index('--')+1:][:2])
for key in ('Action','Front'):
    d=np.load(tmp/(key+'_low.npz'))
    me=bpy.data.meshes.new(key)
    me.from_pydata(d['p'].tolist(),[],d['f'].tolist());me.update()
    uv=me.uv_layers.new(name='UV0')
    uv.data.foreach_set('uv',np.load(tmp/(key+'_uv.npy')).ravel())
    me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool))
    me.normals_split_custom_set(d['n'].reshape(-1,3).tolist());me.update();me.calc_tangents(uvmap='UV0')
    def get(name,k):
        x=np.empty(len(me.loops)*k,'f');me.loops.foreach_get(name,x);return x.reshape(-1,3,k)
    np.savez(tmp/(key+'_frame.npz'),n=get('normal',3),t=get('tangent',3),s=get('bitangent_sign',1))
    print(key,len(me.polygons),flush=True)
