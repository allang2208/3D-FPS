"""Repair the negative side of each boot and replace the pinched poles of rounded accessories."""
import json,os
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates
root=Path(os.environ['DN_WORK'])
old=Path(os.environ['AF_13'])
def unit(q):return q/np.maximum(np.linalg.norm(q,axis=-1,keepdims=True),1e-11)
def normal(q):return unit(np.cross(np.gradient(q,axis=1),np.gradient(q,axis=0)))
def edge_report(d):
    t=np.array(d['triangles'])
    # Count use of geometric edges separately from index edges. Seam vertices may be split.
    v=np.array(d['positions'])
    tags=np.repeat([name for name,_ in d['sections']],[n for _,n in d['sections']])
    info={}
    for label,q in [('indices',t),('positions',np.unique(v,axis=0,return_inverse=True)[1].ravel()[t])]:
        edges=np.sort(np.stack([q,np.roll(q,1,axis=1)],axis=2).reshape(-1,2),axis=1)
        keys,idx,c=np.unique(edges,axis=0,return_counts=True,return_inverse=True)
        use=np.flatnonzero(c[idx.ravel()]>2)//3
        info[label]={'shared_by_more_than_two':int(np.sum(c>2)),'parts':np.unique(tags[use]).tolist(),
                     'collapsed':int((keys[:,0]==keys[:,1]).sum())}
    return info
def boot_strip(boot):
    # Wrap all the way around the 40-column last before interpolating. R6's 3-column
    # pad stopped at -3 whereas the outer seam travels to -4.83.
    foot=np.pad(boot[:,:-1],((0,0),(7,7),(0,0)),mode='wrap')
    y,x=np.meshgrid(np.linspace(0,1,28),np.linspace(0,1,14),indexing='ij')
    coords=[1.65+y*9.47,7.-(2.12+x*2.71)]
    def at(m):return np.stack([map_coordinates(q,coords,order=1,mode='nearest') for q in m.transpose(2,0,1)],axis=2)
    direction=unit(at(normal(foot)))
    return at(foot)+direction*(.244+.093*np.sin(np.pi*x))[:,:,None],direction
def stitch_on(path,p):
    # Carry the cylindrical saddle thread with its rest-length position down the seam.
    lengths=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
    points=p.reshape(-1,2,5,3)
    q=np.c_[np.arange(len(points)),np.arange(len(points))+.68]*.55+.1
    q*=min(1.,(lengths[-1]-.055)/q.max())
    targets=np.stack([np.interp(q,lengths,c) for c in path.T],2)
    offset=points-points[:,:,:4].mean(axis=2,keepdims=True)
    return (targets[:,:,None,:]+offset).reshape(-1,3)
def rebuild():
    d=json.loads((old/'Game/Traveler.json').read_bytes())
    report={'R13':edge_report(d)}
    v=np.array(d['positions']);n=np.array(d['normals']);uv=np.array(d['uv']);tri=np.array(d['triangles'])
    slots=np.array(d['slots']);chunks=[];labels=[];keys=[];cursor=0
    patch=None
    for name,count in d['sections']:
        f=tri[cursor:cursor+count];idx=np.unique(f);slot=int(slots[cursor])
        cursor+=count
        if name in ('Boot_l','Boot_r'):
            boot=v[idx].reshape(19,41,3)
        if name=='Lace_guard' and len(np.unique(v[idx],axis=0))!=len(idx):
            strip,dirn=boot_strip(boot)
            nn=normal(strip).reshape(-1,3)
            if (nn*n[idx]).sum()<0:nn=-nn
            v[idx]=strip.reshape(-1,3);n[idx]=nn
            patch=strip[:,-2]+dirn[:,-2]*.034
        elif name=='Lace_guard':
            strip=v[idx].reshape(28,14,3)
            patch=strip[:,-2]+unit(n[idx].reshape(28,14,3)[:,-2])*.034
        elif name=='Guard_thread' and patch is not None:
            v[idx]=stitch_on(patch,v[idx]);patch=None
        if name=='Turned_boot_trim':
            # Turn the ends of the ankle band under the tongue. The two buckles
            # and the visible radius of the calf are unchanged.
            band=v[idx].reshape(-1,41,3)
            angle=np.arange(41)*np.pi/20.
            tuck=np.clip((np.cos(angle)-.59)/.29,0.,1.)
            band[4:,:,1]-=.67*(tuck*tuck*(3.-2.*tuck))[None,:]
            v[idx]=band.reshape(-1,3)
        if name in ('Saddlebag','Bag_flap','Pouch_ear','Pencil_pocket','Indigo_journal'):
            # Keep the leather's edge loops and UV border. Replace almost-coincident
            # sliver triangles with one fan on each side facing outwards.
            strips=idx.reshape(11,-1)
            middle=f.reshape(10,-1,3)[1:9].reshape(-1,3)
            caps=[]
            for end,row in [(0,1),(-1,-2)]:
                q=strips[row];pole=strips[end,0]
                v[pole]=v[strips[end,:-1]].mean(0)
                uv[pole]=uv[strips[end,:-1]].mean(0)
                direction=unit(v[pole]-v[strips[5,:-1]].mean(0))
                n[pole]=direction
                fan=np.stack([np.full(len(q)-1,pole),q[:-1],q[1:]],axis=1)
                P=v[fan]
                if np.sum(np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0])@direction)>0:fan=fan[:,::-1]
                caps.append(fan)
            f=np.vstack([caps[0],middle,caps[1]])
        chunks.append(f);labels.append([name,len(f)]);keys+=[slot]*len(f)
    source,rev=np.unique(np.vstack(chunks),return_inverse=True)
    d.update(positions=v[source].round(6).tolist(),normals=n[source].round(7).tolist(),uv=uv[source].round(7).tolist(),
             triangles=rev.reshape(-1,3).tolist(),weights=[d['weights'][int(i)]for i in source],slots=keys,sections=labels)
    report['R14']=edge_report(d)
    (root/'Author/Guard.json').write_text(json.dumps(report,indent=2))
    (root/'Game/Traveler.json').write_text(json.dumps(d,separators=(',',':')))
    print('Traveler',len(source),len(keys),report)
if __name__=='__main__':rebuild()
