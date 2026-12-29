"""Trace the left rear panel against the actual body geometry read from UE RenderData.
Determine the importer axis convention from unmodified faces, then measure the corrected patch.
No scene, actor or material override is needed.
"""
from pathlib import Path
from itertools import permutations,product
import sys,json
import numpy as np
from scipy.spatial import cKDTree
from slide_exports import read
from rear_coverage import depth,YY,ZZ
base=Path(sys.argv[1])
out=base/'SlideRepair_R2'
geom=out/'RenderData'
model=np.load(out/'repair.npz')
orig=np.load(base/'SlideRepair_R1/Finish/repair.npz')
art=model['v'].astype(float);indices=model['t']
flipped=np.flatnonzero((indices[:len(orig['t'])]!=orig['t']).any(1))
anchors=np.setdiff1d(np.arange(len(orig['t'])),flipped)
def normalize(t):
    r=t.argmin(1)
    return t[np.arange(len(t))[:,None],(r[:,None]+np.arange(3))%3]
def key(t):
    a=normalize(t).astype(np.int64)
    return (a[:,0]*len(art)+a[:,1])*len(art)+a[:,2]
def load_render(rig,lod):
    with (geom/(rig+'_'+str(lod)+'.bin')).open('rb') as f:
        nv,nt=np.fromfile(f,dtype='<i4',count=2)
        v=np.fromfile(f,dtype='<f4',count=3*nv).reshape(-1,3)
        t=np.fromfile(f,dtype='<i4',count=3*nt).reshape(-1,3)
    return v,t
def align(rig):
    raw,ts,_,unrelated,_=read(out,rig)
    slide=raw[ts[np.setdiff1d(np.arange(len(ts)),unrelated)]]
    matrix=np.linalg.lstsq(np.column_stack([slide.reshape(-1,3),np.ones(slide.size//3)]),art[indices].reshape(-1,3),rcond=None)[0]
    pts,t=load_render(rig,0)
    tree=cKDTree(pts)
    sample=slide[::103,0]
    axes=[np.eye(3)[list(k)]*s for k in permutations([0,1,2]) for s in product([-1,1],repeat=3)]
    basis=min(axes,key=lambda m:float(np.median(tree.query(sample@m)[0])))
    dist,ids=tree.query(slide.reshape(-1,3)@basis)
    if np.median(dist)>.0001:raise RuntimeError('Unknown Unreal basis '+rig+' '+str(np.percentile(dist,[5,50,95])))
    def project(p):return p@basis.T@matrix[:3]+matrix[3]
    loc=project(pts)
    # Unique vertex key for every surviving original triangle, including UV/hard-edge splits.
    diff,idx=cKDTree(art).query(loc)
    close=(diff[t]<.002).all(1)
    mapped=idx[t[close]]
    model_keys=key(indices)
    matching=np.isin(model_keys,key(mapped))
    reversed_=np.isin(model_keys,key(mapped[:,::-1]))
    reverse=int(reversed_[anchors].sum())>int(matching[anchors].sum())
    if reverse:matching,reversed_=reversed_,matching
    count=int(matching[flipped].sum())
    summary=dict(unchanged_reference_winding=int(matching[anchors].sum()),
        reversed_in_repaired_region=int(reversed_[flipped].sum()),corrected_faces_in_render_data=count,
        total_corrected_faces=len(flipped),added_sight_faces=int(matching[len(orig['t']):].sum()))
    if count!=len(flipped) or summary['reversed_in_repaired_region']:
        raise RuntimeError('Unexpected facing '+rig+' '+str(summary))
    if rig=='single':
        checks=[]
        camera=(1.,.55,.28)
        # Restrict the wall test to the former left rear opening, away from the ejection port and iron notch.
        uy=YY[(YY>9)&(YY<54)];uz=ZZ[(ZZ>16)&(ZZ<30)]
        _,ref=depth(art,indices,camera,uy,uz)
        mask=ref>8.5
        for lod in range(4):
            xyz,faces=load_render(rig,lod)
            if reverse:faces=faces[:,::-1]
            full,front=depth(project(xyz),faces,camera,uy,uz)
            checks.append(dict(lod=lod,rays=int(mask.sum()),missing_outer_wall=int((mask&(front<0)).sum()),
                               through_to_background=int((mask&(front<-1e4)).sum())))
        summary['rear_panel']=checks
    return summary
report={}
for rig in json.loads((out/'Rigs/hosts.json').read_text()):
    if not (geom/(rig+'_0.bin')).exists():continue
    report[rig]=align(rig)
    print('VB05',rig,report[rig],flush=True)
if len(report)==7:
    (out/'render_coverage.json').write_text(json.dumps(report,indent=2))
