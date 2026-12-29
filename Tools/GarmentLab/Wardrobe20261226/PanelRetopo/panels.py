"""Per-wedge authoring exchange. The render stream and source stream have different index domains."""
from pathlib import Path
import json
import csv
import hashlib
import numpy as np
import struct
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
work=ROOT/'Work/KaitlinPanelRetopo'
ward='Characters/ModularOutfit20260924/'
keys={'BlueOwner':'Wardrobe20261226/KaitlinHem01/SK_Blue_Kaitlin_Owner_Cover46',
      'BlueWorld':'Wardrobe20261226/Contact27/Hip02/SK_Blue_Kaitlin_shirt',
      'GuardOwner':'PriestessGuardSet20261222/Cuirass/Wear/Kaitlin/SK_PG_Cuirass_Kaitlin_owner',
      'GuardWorld':'PriestessGuardSet20261222/Cuirass/Wear/Kaitlin/SK_PG_Cuirass_Kaitlin_world'}
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def reference(p):
    return '/Game/'+p+'.'+p.split('/')[-1]
def manifest():
    cfg=json.loads((ROOT/'Content/ColdSteelData/modular_outfits.json').read_bytes())['body_variants']['kaitlin']['items']
    items=[]
    for key,short in keys.items():
        package=ward+short
        item='ue_blue_mage_robe' if key.startswith('Blue') else 'ue_priestess_guard_cuirass'
        branch='rig_meshes' if key.endswith('World') else 'owner_body_meshes'
        assert cfg[item][branch]['Kaitlin']==reference(package),(key,'unexpected production path')
        items.append(dict(key=key,item=item,branch=branch,package=package,sha256=digest(ROOT/'Content'/(package+'.uasset'))))
    return items

def save(dest,data):
    if not data:raise ValueError('No rows')
    with dest.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)

def read_slots(file):
    return {int(i):name for i,name in csv.reader(file.read_text(encoding='utf-8-sig').splitlines())}

def render(file):
    slots=read_slots(file.with_suffix('.slots'))
    with file.with_suffix('.render').open('rb') as f:
        magic,n,ni,nuv,ns=struct.unpack('<5i',f.read(20))
        assert magic==1701 and ni%3==0
        sections=np.fromfile(f,'<i4',ns*7).reshape(ns,7)
        indices=np.fromfile(f,'<i4',ni).reshape(-1,3)
        dt=np.dtype([('p','<f4',3),('t','<f4',4),('n','<f4',4),('u','<f4',(nuv,2)),('c','u1',4),('b','<i4',(12,2))])
        vertices=np.fromfile(f,dt,n)
        assert n==len(vertices) and f.read()==b'' and indices.max()<n and indices.min()>=0
    return vertices,indices,sections,slots

def source(file):
    groups=read_slots(file.with_suffix('.groups'))
    with file.with_suffix('.source').open('rb') as f:
        magic,nt,nuv=struct.unpack('<3i',f.read(12))
        assert magic==1702
        dt=np.dtype([('tri','<i4'),('part','<i4'),('vi','<i4'),('v','<i4'),
                     ('p','<f4',3),('n','<f4',3),('t','<f4',3),('s','<f4'),('c','<f4',4),('u','<f4',(nuv,2)),('b','<u4')])
        a=np.fromfile(f,dt)
        assert nt*3==len(a) and f.read()==b'',(file,nt,nuv,dt.itemsize,len(a))
        assert np.isfinite(a['n']).all()
    return a,groups

def rowskey(arrays):
    # Bitwise keys. Ignore the sign bit of a zero float.
    q=[]
    for a in arrays:
        a=np.ascontiguousarray(a.reshape(len(a),-1))
        if a.dtype.kind=='f':a=a+np.float32(0.)
        q.append(a.view('u1'))
    v=np.concatenate(q,axis=1)
    return v.view('V%d'%v.shape[1]).ravel()
def packed(a,fields):
    return rowskey([a[k] for k in fields])
def norm(a):
    return a/np.maximum(1.e-20,np.linalg.norm(a,axis=-1,keepdims=True))
def angle(a,b):
    return 2*np.degrees(np.arcsin(np.clip(np.linalg.norm(norm(a.astype(float))-norm(b.astype(float)),axis=-1)/2,0.,1.)))
def diagnostics(folder):
    rows=[]
    for name in keys:
        for lod in range(3):
            file=folder/(name+'_'+str(lod))
            v,t,ss,slots=render(file)
            src,groups=source(file) if file.with_suffix('.source').exists() else (None,{})
            for s,vs,n,i,nt,disabled,cloth in ss:
                q=v[vs:vs+n]
                slot=slots[s]
                mesh=None if src is None else src[np.isin(src['part'],[k for k,val in groups.items() if val==slot])]
                row=dict(key=name,lod=lod,part=slot,tris=int(nt),render=int(n),disabled=int(disabled),cloth=int(cloth),
                    src_vids=0 if mesh is None else len(np.unique(mesh['v'])),src_vi=0 if mesh is None else len(np.unique(mesh['vi'])))
                for fields in ('p','pu','puc','pucb','pucbn','pucbt','pucbnt'):
                    row[fields]=len(np.unique(packed(q,fields)))
                k=packed(q,'pucb')
                order=np.argsort(k)
                match=(k[order[1:]]==k[order[:-1]])
                j,l=order[:-1][match],order[1:][match]
                for field in ('n','t'):
                    degrees=angle(q[field][j,:3],q[field][l,:3]) if len(j) else [0.]
                    for p in (25,50,90,99):
                        row[field+str(p)]=round(float(np.percentile(degrees,p)),4)
                rows.append(row)
                if not lod and name.endswith('Owner'):
                    print(name,slot,*[row[k] for k in ('tris','render','src_vids','src_vi','pucb','pucbn','pucbt','n50','n90','t50','t90')])
    save(folder/'splits.csv',rows)
if __name__=='__main__':
    folder=work/sys.argv[1]
    folder.mkdir(parents=True,exist_ok=True)
    if sys.argv[2:]==['inputs']:
        (folder/'input.json').write_text(json.dumps(manifest(),indent=2),encoding='utf8')
    else:diagnostics(folder)
