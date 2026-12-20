"""Resolve the original gun frames. M4 sockets service M16 and the tactical AKM, SVCh uses SVD.
No host-space bounds inference: retain stock triangle feet or use the authored Saiga contact recipe."""
import sys,json,numpy as np
from pathlib import Path
from atlas import pack,planar,per_face,unit
dst,tmp=[Path(p).resolve() for p in sys.argv[1:3]]
seats=tmp/'mounts'
result=tmp/'fitted';result.mkdir(exist_ok=True)
def box(lo,hi):
    x,y,z=lo;X,Y,Z=hi
    p=np.array([(x,y,z),(X,y,z),(X,Y,z),(x,Y,z),(x,y,Z),(X,y,Z),(X,Y,Z),(x,Y,Z)])
    quads=np.array([(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    return p,quads[:,[0,1,2,0,2,3]].reshape(-1,3)
def combine(parts):
    pp=[];ff=[];n=0
    for v,f in parts:pp.append(v);ff.append(n+f);n+=len(v)
    return np.vstack(pp),np.vstack(ff)
def transform(p,t):
    return p@t[:3,:3].T+t[:3,3]
def seats_for(key):
    saiga=key.startswith('Saiga')
    source='AKM_'+key[-1] if saiga else key
    d=json.loads((seats/(source+'.json')).read_text())
    z=np.load(seats/(source+'.npz'))
    T=np.array(d['frame'])
    keys=[len(d['pieces'])-1]
    if key=='M24':keys=[1,2]
    raw=[(z['p'+str(i)],z['f'+str(i)]) for i in keys]
    if saiga:
        # Saiga12KCommon/produce_assets.py originally removes the AKM saddle and uses this local shoe.
        outer=transform(z['p0'],T)[:,0].min()+1.5
        v,f=box((14.4,-330,49.5),(max(outer,16.9),-290,64.5))
        raw=[(transform(v,np.linalg.inv(T)),f)]
        off=np.eye(4);off[:3,3]=[0,-40,-13]
        if key.endswith('2'):
            off[0,0]=off[2,2]=-1
            off[:3,3]=[1.6,-40,2*56.99730664491653-13]
        T=off@T
        d['sockets']={k:list(transform(np.array(v),off)) for k,v in d['sockets'].items()}
        d['bearing']='Tools/Saiga12KCommon/produce_assets.py • replacement saddle and offset'
        d['pieces']=['Saiga12K contact']
    elif key.startswith('HK416'):
        # Original mount_low has a long shoulder, a key between its outer land and the new saddle closes the remaining return.
        raw.append(box((-66.5,-7.6,22.4),(-43.35,7.6,26.66)))
    elif key=='M24':
        raw.append(box((-61.5,-9.12,22.65),(-25.7,9.12,33.63)))
    d['frame']=T.tolist()
    d['body_scale']=.70 if key in ('M1911','G18','DanWesson715','PitViper2011','RSH12') else 1.
    d['finish']='polymer_715' if key=='DanWesson715' else 'graphite'
    d['bearing_slots']=[d['pieces'][i] for i in (keys if not saiga else [0])]
    return d,combine(raw)
items={}
def one(key):
    d,(v,f)=seats_for(key)
    # Preserve installed vertex positions, remove zero-area donor faces before UV work.
    v,remap=np.unique(v,axis=0,return_inverse=True)
    f=remap.flatten()[f]
    area=np.linalg.norm(per_face(v[f]),axis=1)
    f=f[area>1.e-8]
    charts=list(planar(v,f,True))
    # Unlike the inscription and lens, the covered bearing uses the satin grain strip.
    # Split along short chart axes when height constrained. Orient longer sides along U.
    def sortlong(q):
        if np.ptp(q[:,:,0])<np.ptp(q[:,:,1]):q=q[:,:,[1,0]]*[1,-1]
        return q-q.min((0,1))
    charts=[(i,sortlong(q)) for i,q in charts]
    uv,s=pack(charts,4096,232,3 if len(charts)>250 else 5,len(f),8)
    uv=(uv+[0,3864])/4096.
    n=unit(per_face(v[f]))
    normal=np.repeat(n[:,None],3,axis=1)
    d.update(bearing_triangles=len(f),bearing_islands=len(charts),bearing_uv_area=float(np.abs(np.linalg.det(uv[:,1:]-uv[:,:1])).sum()*.5))
    np.savez(result/(key+'.npz'),p=v,f=f,n=normal,uv=uv)
    print(key,len(f),len(charts),round(s,2),flush=True)
    items[key]=d
for name in sorted([p.stem for p in seats.glob('*.json')]+['Saiga12K_1','Saiga12K_2']):
    one(name)
(tmp/'fitted.json').write_text(json.dumps(items,indent=2))
