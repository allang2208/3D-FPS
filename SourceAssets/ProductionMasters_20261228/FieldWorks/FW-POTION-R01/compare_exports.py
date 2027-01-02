"""Compare generated FBX geometry against formal exports. Ignore writer IDs, paths, timestamps."""
import sys,json
from pathlib import Path
import numpy as np

def compare(reference,produced,parser):
    sys.path.insert(0,str(parser))
    from compare_fbx import geom
    a,left,slots=geom(reference)
    b,right,newslots=geom(produced)
    if slots!=newslots:raise ValueError('Material order '+reference.name)
    changes=[k for k in set(a)|set(b) if a.get(k)!=b.get(k)]
    values={}
    for key in ('Normals','Tangents','Binormals','Vertices','Color','UV'):
        if len(left.get(key,[]))!=len(right.get(key,[])):raise ValueError('Shape '+key)
        for i,(x,y)in enumerate(zip(left.get(key,[]),right.get(key,[]))):
            if key=='Normals':
                x=x.reshape(-1,3)[left['NormalsIndex'][i]];y=y.reshape(-1,3)[right['NormalsIndex'][i]]
            if x.shape!=y.shape:raise ValueError('Shape '+key)
            if not np.isfinite(y).all():raise ValueError('Finite '+key)
            delta=np.abs(x-y)
            values[key]=max(values.get(key,0.),float(np.max(delta)))
    return dict(name=reference.name,changedDomains=changes,slots=slots,points=sum(v.size//3 for v in left['Vertices']),
                corners=sum(v.size for v in left['PolygonVertexIndex']),maxPerChannel=values)

def against(work,project,source):
    parser=project/'Tools/AssetHygiene/SourceConsolidation/DungeonSources/DS-GOLD-R01'
    snapshots=[]
    for output in sorted(work.rglob('*.fbx')):
        if output.parent.name=='Meshes':continue
        if output.parent.name=='Approved':
            expected=source/output.name
        else:
            expected=project/'SourceAssets/AlchemyMaterials20261015'
            if output.parent.parent.name=='V4':expected=expected/'VisualRefineV4'
            expected=expected/'Export'/output.name
        snapshots.append(compare(expected,output,parser))
    return snapshots
