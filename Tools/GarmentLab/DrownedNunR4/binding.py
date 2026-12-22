"""Map each of the six new render grids to its matching R3-authoring cage by
panel coordinate, with a local frame rest offset for the re-sculpted hem."""
import bpy,json,os
from pathlib import Path
import numpy as np
w=Path(os.environ['DN_WORK']);a=w/'Author';e=w/'Export'
cuts=json.loads((a/'layout_loops.json').read_text())
clothes=bpy.data.collections['02 | Habit - double hems']
proxies=bpy.data.collections['04 | Physics cages - exclude from GLB']
def unit(q):return q/np.maximum(np.linalg.norm(q,axis=-1,keepdims=True),1e-12)
record={};out={}
for obj in proxies.objects:
    key=obj['piece'];D=cuts[key]
    rows,n=D['original'];new=clothes.objects[key];grid=new.data
    closed=D['type']=='closed'
    if key=='Gown':
        cy=np.rint(np.linspace(0,rows-1,40)).astype(int)
        cx=np.rint(np.arange(96)*n/96.).astype(int)
    else:
        cy=np.unique(np.r_[np.arange(0,rows,2),rows-1])
        cx=np.arange(0,n,2) if closed else np.unique(np.r_[np.arange(0,n,2),n-1])
    # Each turned lip maps to its genuine fabric edge, never through to the underskirt.
    ry=D['rows']+[rows-1,rows-1];rx=D['columns']
    if not closed:rx=[0]+rx+[n-1]
    x=np.interp(rx,np.r_[cx,n] if closed else cx,np.arange(len(cx)+int(closed)))
    y=np.interp(ry,cy,np.arange(len(cy)))
    x,y=np.meshgrid(x,y);x=x.ravel();y=y.ravel()
    cols=len(cx);i=np.minimum(np.floor(x).astype(int),cols-(1 if closed else 2))
    j=np.minimum(np.floor(y).astype(int),len(cy)-2)
    u=x-i;v=y-j;ll=j*cols+i;rr=j*cols+(i+1)%cols
    ids=np.stack([ll,np.where(v>=u,ll+cols,rr+cols),np.where(v>=u,rr+cols,rr)],1)
    bary=np.stack([1.-np.maximum(u,v),np.where(v>=u,v-u,v),np.where(v>=u,u,u-v)],1)
    points=np.array([v.co[:] for v in obj.data.vertices])
    rest=np.array([v.co[:] for v in grid.vertices])
    tris=points[ids]
    t=unit(tris[:,1]-tris[:,0]);z=unit(np.cross(t,tris[:,2]-tris[:,0]));b=unit(np.cross(z,t))
    delta=rest-(bary[:,:,None]*tris).sum(1)
    offset=np.einsum('ij,ikj->ik',delta,np.stack([t,b,z],1))
    k=key+'_'
    out[k+'rest']=rest.astype('f');out[k+'nodes']=ids.astype('i');out[k+'bary']=bary.astype('f');out[k+'TBN']=offset.astype('f')
    for group in ['ClothPin','MaxDistanceNormalized']:
        gi=new.vertex_groups[group].index
        out[k+group]=np.array([sum(i.weight for i in v.groups if i.group==gi) for v in grid.vertices],dtype='f')
    record[key]=dict(render=len(rest),proxy=len(points),slot=obj.name)
np.savez_compressed(e/'DN_SurfaceBindings_R4.npz',**out)
(e/'DN_SurfaceBindings_R4.json').write_text(json.dumps(dict(pieces=record,
    basis='Blender local metres Z-up. vertex indices before FBX seam splitting. Match rest and piece when importing.',
    formula='q=proxy[nodes]. T=unit(q1-q0). N=unit(cross(T,q2-q0)). B=cross(N,T). P=sum(bary[i]*q[i])+TBN.x*T+TBN.y*B+TBN.z*N.',
    usage='LOD0 authoring data only, not a bound UE asset. Overlay trims follow their underlying garment separately.'),indent=2))
print(record)
