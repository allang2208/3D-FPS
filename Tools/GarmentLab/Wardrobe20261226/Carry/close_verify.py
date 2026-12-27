"""Verify isolated reduction candidates. Reject drift of LOD0, rig, bindings or seam colours."""
from close_stage import *
import metrics as mm
import numpy as np
from scipy.spatial import cKDTree
from collections import Counter
jobs=read(root/'jobs.json')
initial=read(review_dir/'loaded.json')
directory=root/'Geometry'
def from_stage(k):
    # Read the binary captured by the second engine process with the regular wardrobe reader.
    return mm.unpack(k,folder=directory)
def test(k,r,info):
    if sha(packfile(r['ref']))!=read(root/'candidatesR2.json')[k]:raise ValueError(k)
    if r['kind']=='usage':
        return dict(issues=[] if info['nanite']and 'OPAQUE'in info['blend']else ['usage'])
    spec=initial['meshes'][k]
    oldb,a=mm.unpack(k)
    b,z=from_stage(k)
    issues=[]
    if b!=oldb or spec['slots']!=info['slots']or spec['nanite']!=info['nanite']:issues.append('bindings')
    if len(z)!=3 or not all(hi['tris']>lo['tris']>0 and hi['size']>lo['size']for hi,lo in zip(z,z[1:])):issues.append('levels')
    for attr in ('v','t','normal','tex','w','sec'):
        if not np.array_equal(z[0][attr],a[0][attr]):issues.append('base '+attr)
    if b:
        if info['skeleton']!=spec['skeleton']or info['physics']!=spec['physics']:issues.append('rig')
        mask=np.fromfile(directory/(k+'.rgba'),'u1').reshape(-1,4)
        previous=np.fromfile(cache/'Masks'/(k+'.rgba'),'u1').reshape(-1,4)
        if not np.array_equal(mask[:len(a[0]['v'])],previous[:len(a[0]['v'])]):issues.append('colours')
        if sum(len(x['v'])for x in z)!=len(mask):issues.append('mask')
    else:
        if info['simple']!=spec['simple']or info['convex']!=spec['convex']:issues.append('collision')
    stats=[];offset=0
    for i,q in enumerate(z):
        v,t,n,w=q['v'],q['t'],q['normal'],q['w']
        cross=np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]])
        areas=np.linalg.norm(cross.astype('d'),axis=1)
        if not np.all(np.isfinite(areas))or not np.all(np.isfinite(n))or (areas<1.e-7).any():issues.append('degenerate'+str(i))
        if np.any(np.sum(n*n,axis=1)<.8):issues.append('normal'+str(i))
        if set(mm.slots(q))!=set(mm.slots(a[0])):issues.append('sections'+str(i))
        if b:
            bound=np.bincount(w['v'],weights=w['w'],minlength=len(v))
            if np.any(abs(bound[np.unique(t)]-1.)>.001) or (w['b']<0).any()or (w['b']>=len(b)).any():issues.append('weights'+str(i))
        distances=cKDTree(v).query(a[0]['v'])[0]
        row=dict(level=i,triangles=q['tris'],vertices=len(v),screen=q['size'],area_cm2=float(areas.sum()*.5),p95_vertex_cm=float(np.percentile(distances,95)),peak_vertex_cm=float(distances.max()))
        if i and abs(row['area_cm2']/stats[0]['area_cm2']-1.)>.10:issues.append('area'+str(i))
        if b:
            current=mask[offset:offset+len(v),2]
            row.update(mask_range=[int(current.min()),int(current.max())])
            if i and row['mask_range']!=stats[0]['mask_range']:issues.append('maskrange'+str(i))
            offset+=len(v)
        stats.append(row)
    return dict(issues=issues,levels=stats,old=[v['tris']for v in a])
def verify():
    reloads=read(root/'stage_check.json');results={}
    for k,r in jobs.items():
        results[k]=test(k,r,reloads[k])
    print('CARRY_VERIFY',len(results),'issues',Counter(e for q in results.values()for e in q['issues']),'affected',sum(bool(q['issues'])for q in results.values()))
    save(work/'Close27/geometry.json',results)
if __name__=='__main__':verify()
