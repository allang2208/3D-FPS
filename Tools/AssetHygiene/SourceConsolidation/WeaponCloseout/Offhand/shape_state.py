"""Fingerprint forged blades directly after the neck/bevel solver, before material bake."""
from pathlib import Path
import bpy,sys,json,numpy as np,hashlib
def profile(me):
    me.calc_loop_triangles()
    vertices=np.empty(3*len(me.vertices),dtype='f4');me.vertices.foreach_get('co',vertices)
    tris=np.empty(3*len(me.loop_triangles),dtype='i4');me.loop_triangles.foreach_get('vertices',tris)
    corner=np.empty(3*len(me.loop_triangles),dtype='i4');me.loop_triangles.foreach_get('loops',corner)
    v=vertices.reshape(-1,3)[tris].reshape(-1,3,3)
    # Match by triangle orientation, independent of the initial corner and enumeration order.
    order=np.lexsort((v[:,:,2],v[:,:,1],v[:,:,0]),axis=1)[:,0,None]
    offset=(order+np.arange(3))%3
    arr=v[np.arange(len(v))[:,None],offset,:].reshape(-1,9)
    indexes=np.lexsort(arr[:,::-1].T)
    h=lambda a:hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
    uv={}
    for layer in me.uv_layers:
        values=np.empty(2*len(layer.data),dtype='f4');layer.data.foreach_get('uv',values)
        data=values.reshape(-1,2)[corner].reshape(-1,3,2)
        uv[layer.name]=h(data[np.arange(len(v))[:,None],offset,:][indexes])
    return dict(v=len(me.vertices),tris=len(v),xyz=h(arr[indexes]),uv=uv,bounds=[arr.reshape(-1,3).min(axis=0).tolist(),arr.reshape(-1,3).max(axis=0).tolist()])
if __name__=='__main__':
    n,label,obj=sys.argv[1:4]
    p=Path(n).resolve()
    if not p.is_relative_to(Path.cwd()):raise PermissionError(p)
    bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False)
    if bpy.data.libraries:raise ValueError(p)
    out=profile(bpy.data.objects[obj].data)
    with Path(label+'.json').open('x',encoding='utf8')as f:json.dump(out,f,indent=1)
