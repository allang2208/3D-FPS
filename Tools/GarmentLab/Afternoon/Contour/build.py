"""The R8 WhiteDragon assembly, preserving the fixed R2 head and Kaitlin skeleton."""
from pathlib import Path
import sys,runpy
kit=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(kit/'Atelier'),str(kit/'Shell'),str(kit/'Nacre')]
from needle import *
from boots import boot
from wrap import ranks
import scutes
layout=runpy.run_path(str(kit/'Shell/lamella.py'),init_globals={'compact':True})
for attribute in ('u','v','F','size','n','edge'):
    setattr(scutes,attribute,layout[attribute])
def bag_position(start,front,back):
    delta=np.array([2.42,1.58,.12])
    if 'bag_clearance' in globals():delta+=globals()['bag_clearance']
    ends=np.array([front,back],copy=True)
    r=np.deg2rad(globals().get('bag_angle',0.))
    pivot=np.array([25.32,9.70,84.32])
    scale=globals().get('bag_size',1.)
    turn=np.array([[np.cos(r),-np.sin(r),0.],[np.sin(r),np.cos(r),0.],[0.,0.,1.]])*scale
    for p,w,uv,tri,slot,label in M.parts[start:]:
        if r or scale!=1.:p[:]=(p-pivot)@turn.T+pivot
        p+=delta
    if r or scale!=1.:ends=(ends-pivot)@turn.T+pivot
    return ends+delta
def armhole():
    # Bias inserts bind directly to the native underarm vertices, not to a rigid clasp.
    b=M.body;v=b['v'];x,y,z=v.T
    t=np.vstack([b['t'][k[1]//3:k[1]//3+k[2]] for k in b['sec'] if k[0] in (0,1,3)])
    mask=(abs(x)>7)&(abs(x)<22)&(z>115)&(z<137.9)
    mask|=(abs(x)<12.)&(y<-5)&(z>123.8)
    mask|=(abs(x)>23.)&(abs(x)<43.15)&(z>95.)&(z<119.)
    ids,tri=np.unique(t[mask[t].any(1)],return_inverse=True)
    wt=np.zeros((len(v),len(M.names)));src=b['w'];wt[src['v'],src['b']]=src['w']
    top=np.argsort(-wt[ids],axis=1)[:,:8];f=np.take_along_axis(wt[ids],top,axis=1)
    f/=np.maximum(f.sum(1,keepdims=True),1.e-10)
    uv=b['uv'][ids]%1.
    depth=.162+.242*smooth((-y[ids]-5.)/2.)*smooth((z[ids]-124.)/5.)
    bind=np.stack([top,f],-1)
    surface_verts=v[ids]+depth[:,None]*b['n'][ids]
    triangles=tri.reshape(-1,3)[:,::-1]
    M.parts.append((surface_verts,bind,swatch('Ink',uv),triangles,1,'Indigo_gussets'))
    # Roll the neckline and the moving underarm seam into the fitted underlayer.
    edges=np.concatenate([triangles[:,[0,1]],triangles[:,[1,2]],triangles[:,[2,0]]])
    _,where,num=np.unique(np.sort(edges,axis=1),axis=0,return_index=True,return_counts=True)
    rim=edges[where[num==1]]
    unique,edge=np.unique(rim,return_inverse=True)
    i,j=edge.reshape(-1,2).T
    # Separate the fans at native UV seam junctions. A vertical return must
    # belong to at most two triangles when transferred to Unreal's DynamicMesh.
    i=i.copy();j=j.copy()
    repeated=np.flatnonzero(np.bincount(edge.ravel())>2)
    indices=list(unique)
    for vertex in repeated:
        occurrences=[(a,k) for a in (i,j) for k in np.flatnonzero(a==vertex)]
        for channel,station in occurrences[1:]:
            channel[station]=len(indices)
            indices.append(unique[vertex])
    unique=np.asarray(indices)
    count=len(unique)
    v0=surface_verts[unique]
    v1=v[ids[unique]]+.042*b['n'][ids[unique]]
    corners=np.vstack([np.stack([j,i,i+count],1),np.stack([j,i+count,j+count],1)])
    tex=np.tile(swatch('Ink',uv[unique]),(2,1))
    tex[count:,1]+=.001
    M.parts.append((np.vstack([v0,v1]),np.tile(bind[unique],(2,1,1)),tex,corners,1,'Gusset_seams'))
    # Carry the upper back under the neck facing during scapula rotation.
    cloth,weights,N=M.all_layers['Tunic']
    back=cloth[:13,27:54].copy()
    back+=N[:13,27:54]*.3
    back[:4,:,2]+=np.linspace(2.15,.54,4)[:,None]
    surface('Bias_back_stay',back,weights[:13,27:54],'Ink')
def edge_charts():
    # Turn a band toward its centre in UV as well as in space. Constant vertical
    # offsets collapse all vertical hems. Split the two box gussets from the lids.
    result=[]
    for p,w,uv,faces,slot,label in M.parts:
        if label.endswith('_turned') and slot==2:
            base=uv.reshape(3,-1,2)[0]
            midpoint=(base.min(axis=0)+base.max(axis=0))*.5
            uv=np.vstack([base,base+.021*(midpoint-base),base+.048*(midpoint-base)])
        if label in ('Indigo_journal','Pencil_pocket'):
            q=p.reshape(11,-1,3)
            ids=np.arange(len(p)).reshape(*q.shape[:2])
            for lo,hi in ((0,3),(3,6),(6,10)):
                ii=ids[lo:hi+1]
                region=q[lo:hi+1]
                if lo==3:
                    u=np.r_[0,np.cumsum(np.linalg.norm(np.diff(region[1],axis=0),axis=1))]
                    t=np.r_[0,np.cumsum(np.linalg.norm(np.diff(region,axis=0),axis=2).mean(1))]
                    r=np.stack(np.meshgrid(u/u[-1],t/t[-1]),-1)
                    chart=swatch('Ink' if label=='Indigo_journal' else 'Leather',r)
                else:chart=uv[ii]
                result.append((p[ii.ravel()],w[ii.ravel()],chart.reshape(-1,2),grid(*ii.shape)[:,::-1],slot,label))
        else:result.append((p,w,uv,faces,slot,label))
    M.parts[:]=result
def complete(hull):
    # Remove the R4 auxiliary insert, which protrudes from a narrow last.
    M.parts[:]=[x for x in M.parts if x[-1]!='Insole']
    armhole()
    # Join the tucked neckline to the inner collar around the full circumference.
    # The R4 inset starts on a smaller ring, leaving a narrow viewing path on lean.
    collar,cw,normal=M.all_layers['Scarf']
    lip=collar[0]
    lining=next(q for q,w,uv,t,s,k in M.parts if k=='High_neck_lining').reshape(-1,len(lip),3)
    bridge=np.stack([lip,lip-.031*normal[0]+[0,0,.037],lining[0],lining[1]])
    surface('Bias_neck_return',bridge,np.repeat(cw[:1],4,axis=0),'Ink')
    from binding import contact_weights
    contact_weights()
    # Double stitched cuff facing. A narrow indigo tie sits below the returned cuff.
    for side in ('l','r'):
        p,w,N=M.all_layers['Turn_'+side]
        edge=p[2]+.045*N[2]
        stitch('Turnback_purl',edge,w[2],.031,'Stitch',.435)
        p,w,N=M.all_layers['Coat']
        j=4 if side=='l' else -5
        stitch('Bound_vent',p[49:,j]+.056*N[49:,j],w[49:,j],.035,'Stitch',.57)
    # Main assembly writes the same UV channels to the offline and native mesh variants.
    edge_charts()
    if 'hem_finish' in globals():hem_finish()
    if 'stride_bind' in globals():stride_bind(M)
    M.parts[:]=[(p,np.pad(w,((0,0),(0,8-w.shape[1]),(0,0))),uv,t,s,k) for p,w,uv,t,s,k in M.parts]
runpy.run_path(str(kit/'Nacre/build.py'),init_globals=dict(bootmaker=boot,ranks=ranks,complete=complete,bag_position=bag_position,pocket_shift=(13.,-7.2),strap_clearance=globals().get('strap_clearance',0.)))
from distance import author_lods
author_lods(M.parts)
