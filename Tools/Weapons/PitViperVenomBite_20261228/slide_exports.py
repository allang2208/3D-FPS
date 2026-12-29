"""Publish FBX identities only for R5 exports whose edits stay in the selected rear part."""
import hashlib,json
from pathlib import Path
import numpy as np,struct,zlib,sys,collections
base=Path(sys.argv[1])
def load(path):
    with open(path,'rb') as f:
        f.seek(23);version=struct.unpack('<I',f.read(4))[0]
        fmt='<QQQB' if version>=7500 else '<IIIB';n=struct.calcsize(fmt)
        def nodes(loc,end):
            while loc+n<end:
                f.seek(loc);stop,num,size,nlen=struct.unpack(fmt,f.read(n))
                if not stop:return
                name=f.read(nlen).decode('ascii')
                yield name,f.tell(),f.tell()+size,stop
                loc=stop
        def arr(loc):
            f.seek(loc);kind=f.read(1);n,encoded,bytes_=struct.unpack('<III',f.read(12))
            raw=f.read(bytes_)
            return np.frombuffer(zlib.decompress(raw) if encoded else raw,{b'd':'<f8',b'f':'<f4',b'i':'<i4',b'l':'<i8'}[kind])
        for k,a,b,c in nodes(27,path.stat().st_size):
            if k!='Objects':continue
            for kind,i,j,t in nodes(b,c):
                if kind!='Geometry':continue
                cols={name:(x,y,z) for name,x,y,z in nodes(j,t)}
                if 'PolygonVertexIndex' not in cols:continue
                p=arr(cols['Vertices'][0]).reshape(-1,3)
                polys=arr(cols['PolygonVertexIndex'][0])
                _,l,r=cols['LayerElementMaterial']
                mat=arr(next(x for name,x,y,z in nodes(l,r) if name=='Materials'))
                return p,polys,mat

part='PV2 / Slide and sights'
repaired=base/'SlideRepair_R1'
if '--finish' in sys.argv:repaired=repaired/'Finish'
prev=base/'Retopo_R1'
if '--rear-visibility' in sys.argv:
    prev=base/'SlideRepair_R1/Finish'
    repaired=base/'SlideRepair_R2'
def read(folder,rig):
    source=folder/'Rigs'
    parts=json.loads((source/'parts.json').read_text())
    fbx=source/('SK_VB05_'+rig+'.fbx')
    p,raw,slots=load(fbx)
    if not (raw.reshape(-1,3)[:,2]<0).all() or len(slots)*3!=len(raw):raise ValueError(rig)
    tri=np.where(raw<0,-1-raw,raw).reshape(-1,3)
    i=len(tri)-sum(r[2] for r in parts.values())
    for name,(bone,slot,n) in parts.items():
        if name==part:break
        i+=n
    if bone!='WPN_Slide' or slot!='M_VB05_Body' or not np.all(slots[i:i+n]==3):raise ValueError('wrong slide')
    unaffected=np.r_[0:i,i+n:len(tri)]
    if folder==repaired and ('--finish' in sys.argv or '--rear-visibility' in sys.argv):
        points=p[tri[i:i+n]]
        if np.min(np.linalg.norm(points-np.roll(points,-1,axis=1),axis=2))<.00002:
            raise ValueError('Short edge after skin transfer: '+rig)
    return p,tri,slots,unaffected,hashlib.sha256(fbx.read_bytes()).hexdigest()

def ordered_faces(coords,slots):
    # Blender's lettering tessellator can emit identical triangles in a different order.
    # Sort within the material, allowing cyclic start changes but never winding reversal.
    first=np.lexsort(coords.transpose(2,0,1)[::-1],axis=1)[:,0,None]
    rows=coords[np.arange(len(coords))[:,None],(first+np.arange(3))%3].reshape(len(coords),9)
    return rows[np.lexsort(tuple(rows.T[::-1])+(slots,))]

def edges(t):
    a=t.astype(np.int64);b=np.roll(a,-1,axis=1)
    distinct=((a!=b).all(1))
    keys=np.minimum(a,b)*(int(a.max())+1)+np.maximum(a,b)
    _,adjacent=np.unique(keys[distinct].ravel(),return_counts=True)
    return int((adjacent>2).sum())

if __name__=='__main__':
    report={}
    for rig in json.loads((prev/'Rigs/hosts.json').read_text()):
        p,t,m,keep,digest=read(repaired,rig)
        old,orig,slots,retain,_=read(prev,rig)
        if not np.array_equal(m[keep],slots[retain]) or len(keep)!=len(retain):raise ValueError('layout '+rig)
        diff=np.max(np.abs(p[t[keep]]-old[orig[retain]]),axis=(1,2))
        if np.any(diff):
            # Only sort the affected rows. Unchanged rows already match one to one.
            changed=diff!=0
            left=ordered_faces(p[t[keep[changed]]],m[keep[changed]])
            right=ordered_faces(old[orig[retain[changed]]],slots[retain[changed]])
            diff[changed]=np.max(np.abs(left-right),axis=1)
        if '--rear-visibility' in sys.argv:
            # A face can be geometrically identical but invisible on a single-sided material.
            # Require the exact R1 vertex locations even in the part being reoriented.
            last=len(orig)-len(retain)
            changed=np.setdiff1d(np.arange(len(t)),keep)
            source=np.setdiff1d(np.arange(len(orig)),retain)
            before=old[orig[source]]
            after=p[t[changed[:last]]]
            if len(changed)!=last+384 or not np.array_equal(np.sort(before,axis=1),np.sort(after,axis=1)):
                raise RuntimeError('Original slide geometry moved '+rig)
            flipped=np.all(before==after[:,::-1],axis=(1,2))
            same=np.all(before==after,axis=(1,2))
            if not (same|flipped).all() or flipped.sum()!=3267:raise RuntimeError('Unexpected face winding '+rig)
        groups=np.unique(p,axis=0,return_inverse=True)[1].flatten()
        actual=edges(t);coincident=edges(groups[t])
        print('VB05',rig,'triangles',len(t),'outside delta',float(diff.max()),'changed faces',int((diff>0).sum()),'edge counts',actual,coincident)
        if actual or coincident or diff.max()!=0:raise RuntimeError('Scope '+rig)
        report[rig]=dict(sha256=digest,triangles_before=len(orig),triangles_after=len(t),index_nonmanifold=actual,
                         position_nonmanifold=coincident,unchanged_triangles_outside_slide=len(retain),max_other_delta=float(diff.max()))
    (repaired/'exports.json').write_text(json.dumps(report,indent=2))
