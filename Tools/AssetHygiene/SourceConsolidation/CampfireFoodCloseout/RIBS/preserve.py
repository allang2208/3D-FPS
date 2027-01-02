"""One-time extraction record. Never used by independent reconstruction. Requires uncalibrated FBX samples."""
from pathlib import Path
import sys,json,hashlib,base64,zlib
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from compare import sha,LIB,ROOT,get,ue,require,blocks,read

def record(tag,base,folder):
    both=[]
    for stage,el,layout,p in ue(base):
        trial=folder/stage/('SM_'+stage+base+'.fbx')
        v,tr,u,no,_,_=get(trial)
        ix=el['Triangles__VertexInstanceIndex'].ravel()
        require(np.array_equal(tr,el['VertexInstances__VertexIndex'][ix]) and np.array_equal(v,el['Vertices__Position']),base)
        nr=el['VertexInstances__Normal'][ix].astype(float)
        observed=np.empty((len(v),3))
        reference=np.empty_like(observed)
        observed[tr]=no;reference[tr]=nr
        require(np.array_equal(observed[tr],no) and np.array_equal(reference[tr],nr),'Split normal mismatch')
        units=4_000_000
        changes=np.rint((reference-observed)*[1,-1,1]*units)
        require(np.max(abs(changes))<20000,'Excessive angular correction')
        angle=np.degrees(np.arctan2(np.linalg.norm(np.cross(nr,no),axis=1),np.sum(nr*no,axis=1)))
        record=dict(vertexCount=len(v),unitsPerOne=units,maxOriginalAngleDegrees=float(np.max(angle)),
                    orderedVertices=hashlib.sha256(v.astype('<f4').tobytes()).hexdigest(),
                    orderedCorners=hashlib.sha256(tr.astype('<i4').tobytes()).hexdigest(),
                    derivedNormals=hashlib.sha256((no*[1,-1,1]).astype('<f4').tobytes()).hexdigest(),
                    differences=base64.b64encode(zlib.compress(changes.astype('<i2').tobytes(),9)).decode('ascii'))
        both.append(record)
    require(both[0]==both[1],'Raw/cooked geometry must be bit-identical')
    return both[0]

if __name__=='__main__':
    from rebuild import PROJECTS
    label,batch=sys.argv[1:]
    base,_=PROJECTS[label]
    sample=ROOT/'Work/RoastPairs-01a2cd38'/(label+'-'+batch)/'product'
    with (LIB/label/'Inputs/normal_delta.json').open('x',encoding='utf8')as f:
        json.dump(record(label,base,sample),f,indent=2)
