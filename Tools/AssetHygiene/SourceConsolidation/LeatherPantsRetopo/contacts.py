"""Read source corner maps to record which anatomically sensitive surfaces were retained.
Does not load UE or touch production geometry."""
from prepare import *
import numpy as np, struct

def vec_keys(points):
    return np.ascontiguousarray(points+np.float32(0)).view(np.dtype('V12')).reshape(-1)

def inspect(cap,idx):
    with cap.open('rb')as f,idx.open('rb')as g:
        a,parts=struct.unpack('<II',f.read(8))
        b,count=struct.unpack('<II',g.read(8))
        if (a,b,parts,count)!=(0x4c505331,0x4c505332,6,6):raise ValueError('Topology stream mismatch')
        points=[]
        retained=[]
        for part in range(6):
            mat,vertices,triangles=struct.unpack('<III',f.read(12))
            slot,n,amount=struct.unpack('<III',g.read(12))
            if mat!=slot or slot!=part or n!=vertices:raise ValueError('Material group')
            v=np.fromfile(f,'<f4',n*16).reshape(n,16)
            original=np.fromfile(f,'<u4',triangles*3)
            final=np.fromfile(g,'<u4',amount*3)
            points.append(v[np.unique(original),:3])
            retained.append(v[np.unique(final),:3])
    lo=np.vstack([v.min(0)for v in points]).min(0)
    hi=np.vstack([v.max(0)for v in points]).max(0)
    nlo=np.vstack([v.min(0)for v in retained]).min(0)
    nhi=np.vstack([v.max(0)for v in retained]).max(0)
    result=dict(before=[lo.tolist(),hi.tolist()],after=[nlo.tolist(),nhi.tolist()],
                maxAxisDeltaCm=float(max(abs(nlo-lo).max(),abs(nhi-hi).max())))
    if cap.stem.startswith('SK_'):
        rings=[]
        for part,pts in enumerate(points[:4]):
            inner=retained[part]
            alive=np.unique(vec_keys(inner))
            for name,mask in [('waist',pts[:,2]>hi[2]-5.1),('ankle',pts[:,2]<lo[2]+1.1)]:
                required=np.unique(vec_keys(pts[mask]))
                missing=len(np.setdiff1d(required,alive,assume_unique=True))
                rings.append(dict(slot=part,region=name,points=len(required),missing=missing))
        result['contactBands']=rings
    return result

if __name__=='__main__':
    src=WORK/'Capture'/load(PROOF/'Capture.json')['ticket']
    rows={}
    for p in sorted(src.glob('*.src')):
        data=inspect(p,WORK/'Topology'/(p.stem+'.idx'))
        rows[p.stem]=data
        print(p.stem,data['maxAxisDeltaCm'],sum(q['missing']for q in data.get('contactBands',[])))
    save(PROOF/'ContactBands.json',rows)
