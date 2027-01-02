"""Inspect published outputs only in the comparison process after all generators exit."""
import sys,array,hashlib,json,struct,types
import numpy as np
from collections import Counter,defaultdict
from pathlib import Path
from rebuild import ROOT,BLENDER,HERE,KEY,CLOSED,OPEN,TABLE,PROD,JOB,INDEX,require,read,emit,sha,datetime

addon=types.ModuleType('io_scene_fbx')
addon.__path__=[str(BLENDER.parent/'5.1/scripts/addons_core/io_scene_fbx')]
sys.modules[addon.__name__]=addon
from io_scene_fbx.parse_fbx import parse

def inspect(p):
    doc,version=parse(str(p))
    names={0:('root',)}
    nodes={el.id:el for el in doc.elems}
    objects=nodes[b'Objects'].elems
    for obj in objects:
        names[obj.props[0]]=(obj.id,*obj.props[1:])
    links=[(c.props[0],names[c.props[1]],names[c.props[2]],*c.props[3:]) for c in nodes[b'Connections'].elems]
    a={}
    factors=[]
    def descend(node,key):
        for i,val in enumerate(node.props):
            addr=key+':'+str(i)
            if isinstance(val,array.array):
                a[addr]=np.asarray(val)
            else:
                factors.append((addr,node.props_type[i],val))
        counts=Counter()
        for e in node.elems:
            k=e.id.decode()
            descend(e,key+'/'+k+str(counts[k]))
            counts[k]+=1
    descend(nodes[b'GlobalSettings'],'units')
    for j,ob in enumerate(objects):
        if ob.id in (b'Model',b'Geometry',b'Material',b'NodeAttribute'):
            for i,child in enumerate(ob.elems):
                descend(child,str(j)+'/'+child.id.decode()+str(i))
    return (version,list(names.values()),links,factors),a
def pairs(dest):
    for src in (PROD/CLOSED/'FBX',PROD/OPEN,PROD/TABLE/'Mesh'):
        for p in sorted(src.glob('*.fbx')):
            yield p,dest/p.relative_to(PROD)

import re

def align(values):
    """Winding-preserving triangle rotation and correspondence; never allow a different diagonal."""
    require(np.array_equal(np.flatnonzero(values<0),np.arange(2,len(values),3)),'Expected only triangles')
    tri=np.where(values<0,~values,values).reshape(-1,3)
    pivot=np.argmin(tri,axis=1)[:,None]
    rotations=(pivot+np.arange(3))%3
    cycles=np.take_along_axis(tri,rotations,axis=1)
    require(len(set(map(tuple,cycles)))==len(tri),'Duplicate face')
    order=np.lexsort(cycles.T[::-1])
    corners=(np.arange(len(tri))[:,None]*3+rotations)[order].ravel()
    return cycles[order],order,corners,tri

def normalized(meta):
    byname={re.sub(r'\d+:\d+$','',k.split('/')[-1]):a for k,a in meta.items()}
    keyset={'Edges','PolygonVertexIndex','UVIndex','UV','NormalsIndex','Normals','Tangents','Binormals','Materials','Smoothing','Vertices'}
    require(set(byname)==keyset and len(byname)==len(meta),byname.keys())
    cycles,order,corner,tri=align(byname['PolygonVertexIndex'])
    e=byname['Edges']
    edges=np.stack((tri.ravel()[e],np.roll(tri,-1,axis=1).ravel()[e]),axis=1)
    edges=np.sort(edges,axis=1)
    result=dict(points=byname['Vertices'],winding=cycles,edges=edges[np.lexsort(edges.T[::-1])])
    for name in ['UV','Normals']:
        values=byname[name].reshape(-1,2 if name=='UV' else 3)
        result[name]=values[byname[name+'Index']][corner]
    for name in ['Tangents','Binormals']:
        result[name]=byname[name].reshape(-1,3)[corner]
    for name in ['Materials','Smoothing']:
        v=byname[name]
        result[name]=v[order] if len(v)>1 else v
    return result

TOLERANCES={'Normals':2e-6,'Tangents':1e-5,'Binormals':1e-5}
def evidence(a):
    return {'kind':a.dtype.str,'length':int(a.size),'sha256':hashlib.sha256(a.tobytes()).hexdigest()}

def compare_pair(p,q):
    fixed,a=inspect(p)
    against,b=inspect(q)
    require(fixed==against and a.keys()==b.keys() and len(a)>0,p)
    raw=[k for k in a if not np.array_equal(a[k],b[k])]
    proof=dict(sourceSHA256=sha(p),exportSHA256=sha(q),fixedAttributes=True,
               unalignedArrays=raw,arrays=len(a),exactArrays=len(a)-len(raw),
               reference={k:evidence(v) for k,v in a.items()},rebuilt={k:evidence(v)for k,v in b.items()})
    if p.name.startswith('SM_Proof'):
        x,y=normalized(a),normalized(b)
        diff=discrepancy(x,y)
        proof['triangles']=len(x['winding'])
        proof['correspondence']='Vertex ID, oriented triangle, edge pair, UV and normal at each directed corner, material and smoothing by face'
        proof['reorderedTriangles']=int(np.sum(align(a['0/PolygonVertexIndex3:0'])[1]!=align(b['0/PolygonVertexIndex3:0'])[1]))
    else:
        diff={k.split('/')[-1].split('0:')[0]:v for k,v in discrepancy(a,b).items()}
        require(all('/Tangents0:' in k or '/Binormals0:' in k for k in raw),raw)
        proof['triangles']=int((a['0/PolygonVertexIndex3:0']<0).sum())
        proof['correspondence']='Original array order'
    for field,maxerr in diff.items():require(field in TOLERANCES and maxerr<=TOLERANCES[field],(p,field,maxerr))
    proof['maxComponentError']=diff
    return proof

def verify(folder,mode):
    require(folder.resolve()==folder and folder.parents[1]==JOB,folder)
    doc=read(folder/'production.json')
    require(doc['id']==KEY and doc['stage']==mode and all(i['exit']==0 for i in doc['invocations']),mode)
    require(not any(t['rejected']for t in doc['access'].values()),'unexpected reads')
    base=folder/'private'
    outputs={p.name:compare_pair(p,q) for p,q in pairs(base)}
    require(set(outputs)=={p.name for p in base.rglob('*.fbx')} and len(outputs)==10,'FBX members')
    closed=read(PROD/CLOSED/'geometry.json')
    opened=read(PROD/OPEN/'geometry.json')
    puzzle=read(PROD/TABLE/'prepared.json')['recipes'][-1]
    cases=doc['access']['closed']['objects']
    require(len(cases)==53 and len(doc['access']['puzzle']['objects'])==6,'editable scene')
    for level,record in enumerate(closed['lods']):
        key='SM_EquipmentBlueprint_LOD'+str(level)
        require(outputs[Path(record['file']).name]['triangles']==cases[key]['triangles']==record['triangles'],key)
    require(sum(o['triangles']for k,o in cases.items()if not k.startswith('SM_EquipmentBlueprint_LOD'))==closed['master_triangles'],'binding count')
    cover=doc['access']['open']['objects'][opened['mesh']]
    require(outputs[opened['mesh']+'.fbx']['triangles']==cover['triangles']==opened['triangles'],'open case count')
    require(cover['materials']==['DraftBinding','LeafEdges'],'binding slots')
    for n,recipe in enumerate([puzzle['body_position']]+[o['target']for o in puzzle['parts']]):
        key='SM_ProofFrame' if n==0 else 'SM_ProofTile'+str(n)
        pose=doc['access']['puzzle']['objects'][key]
        require(pose['triangles']==outputs[key+'.fbx']['triangles'],key)
        require(np.array_equal(np.asarray([recipe[0]-82,-recipe[1],recipe[2]-96],dtype='f'),pose['position']),key)
    textures={}
    for k in ('BC','ORM','N'):
        name='T_EquipmentDraft_'+k+'.png'
        f=CLOSED/'Textures'/name
        textures[name]=sha(base/f)
        require(sha(PROD/f)==textures[name],name)
    embedded={**textures,'Cover.png':sha(base/CLOSED/'Artwork/Cover.png'),'T_ProofMat.png':sha(base/TABLE/'Spreads/T_ProofMat.png')}
    for key in ('closed','open','portable','puzzle'):
        for name,value in doc['access'][key]['images'].items():
            require(value['packed'] and value['digest']==embedded[name],(key,name))
    glb=CLOSED/'EquipmentBlueprint.glb'
    require(sha(base/glb)==sha(PROD/glb),'GLB bytes')
    require(all(sha(Path(v['physical']))==v['sha256'] for v in doc['inputs']),'input drift')
    compareSHA={k:sha(HERE/k)for k in ('produce.py','rebuild.py','compare.py','entry.json')}
    doc.update(entry=INDEX.as_posix(),tools=compareSHA,fbx=outputs,closed=closed,openCase=opened,
               totalArrays=sum(o['arrays']for o in outputs.values()),
               exactArrays=sum(o['exactArrays']for o in outputs.values()),
               textures=textures,glb=dict(sha256=sha(base/glb),byteExact=True),
               tolerance=TOLERANCES,recorded=datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
               coverage='Closed LOD0/1/2, portable GLB, open casing, proof tray and 5 tiles. IC-BLUEPRINT-R01 remains owner of pages and book icon.',
               runtimeTested=False,passed=True)
    emit(folder/'evidence.json',doc)
    print(folder/'evidence.json',len(outputs),doc['totalArrays'],doc['exactArrays'],flush=True)

def discrepancy(a,b):
    require(a.keys()==b.keys(),'numeric schema')
    result={}
    for k,na in a.items():
        nb=b[k]
        if not np.array_equal(na,nb):
            require(na.shape==nb.shape,k)
            result[k]=float(np.max(np.abs(na-nb)))
    return result
