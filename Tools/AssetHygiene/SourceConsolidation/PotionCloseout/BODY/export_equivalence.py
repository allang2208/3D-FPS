"""Compare all FBX numeric arrays and GLB corners, without requiring stable vertex packing."""
import array
from collections import Counter, defaultdict
import json
from pathlib import Path
import struct
import sys
import types

import numpy as np

from stage import BLENDER, require, sha

pkg = types.ModuleType('io_scene_fbx')
pkg.__path__ = [str(BLENDER.parent/'5.1/scripts/addons_core/io_scene_fbx')]
sys.modules['io_scene_fbx'] = pkg
from io_scene_fbx.parse_fbx import parse

# Blender single-precision bevel UV interpolation can change the last bit.
# Index expansion is done BEFORE taking any numerical difference.
LIMITS = {'position':0, 'normal':0.000002, 'uv':0.00000025, 'tangent':0.0002, 'bitangent':0.0002}


def measure(ref, current, label, maxima):
    require(ref.shape == current.shape, (label, ref.shape, current.shape))
    error = float(np.max(np.abs(ref-current), initial=0))
    require(error <= LIMITS[label], (label,error))
    maxima[label] = max(maxima.get(label,0),error)


def fbx_data(path):
    root,version = parse(str(path))
    objects = next(node for node in root.elems if node.id == b'Objects')
    ids = {o.props[0]:(o.id, *o.props[1:]) for o in objects.elems}
    ids[0] = (b'root',)
    links = next(node for node in root.elems if node.id == b'Connections')
    edges = [(v.props[0],ids[v.props[1]],ids[v.props[2]],*v.props[3:]) for v in links.elems]
    data = defaultdict(dict)
    fixed = []

    def visit(node, key, layer):
        out = []
        for i, value in enumerate(node.props):
            if isinstance(value,array.array):
                require(layer is not None and len(node.props)==1,key)
                data[layer][key] = np.asarray(value)
            else:
                out.append(value)
        if out:
            fixed.append((layer,key,bytes(node.props_type),out))
        seen = Counter()
        for child in node.elems:
            seen[child.id]+=1
            visit(child,key+'/'+child.id.decode()+'#'+str(seen[child.id]),layer)

    for number,obj in enumerate(objects.elems):
        if obj.id not in (b'Model',b'Material',b'Geometry',b'NodeAttribute'):
            continue
        # Internal document identifiers and absolute source paths differ between builds.
        layer = (number,obj.props[1]) if obj.id==b'Geometry' else None
        seen=Counter()
        for child in obj.elems:
            seen[child.id]+=1
            visit(child,child.id.decode()+'#'+str(seen[child.id]),layer)
    return (version,tuple(ids.values()),edges,fixed),dict(data)


def face_order(a,b):
    # Preserve winding. Only the cyclic origin of a face and list order may change.
    def groups(p):
        end = np.flatnonzero(p<0)+1
        require(end[-1]==len(p),'incomplete polygon')
        start = 0
        for i, stop in enumerate(end):
            ids = p[start:stop].tolist()
            ids[-1] = ~ids[-1]
            ix = ids.index(min(ids))
            corners = list(range(start,stop))
            yield tuple(ids[ix:]+ids[:ix]), (i,corners[ix:]+corners[:ix])
            start=stop
    target = dict(groups(b))
    require(len(target)==np.sum(b<0), 'duplicate polygon')
    indices = np.empty(len(a),dtype=np.int32)
    faces = []
    for poly,(_,corners) in groups(a):
        i, mapped = target.pop(poly)
        faces.append(i)
        indices[corners]=mapped
    require(not target,'extra face')
    return np.array(faces), indices


def edge_pairs(p,idx):
    v = np.where(p<0,~p,p)
    following = np.roll(v,-1)
    following[p<0] = v[np.r_[0,np.flatnonzero(p<0)[:-1]+1]]
    keys = np.minimum(v[idx],following[idx]).astype(np.int64) << 32
    return np.sort(keys + np.maximum(v[idx],following[idx]))


def fbx(ref, current):
    meta,a = fbx_data(ref)
    other,b = fbx_data(current)
    require(a.keys() == b.keys(), ref)
    for j,(m,n) in enumerate(zip(meta,other)):
        if m != n:
            first = next(((x,y) for x,y in zip(m,n) if x != y),None) if j else None
            raise RuntimeError((ref.name,'FBX metadata',j,str(first)[:300]))
    maxima={}
    result = dict(source=sha(ref), generated=sha(current), meshes=len(a), arrays=0,
                  exact=0, reindexedFaces=0, maxComponentError=maxima, nonBitExact={})
    for mesh,r in a.items():
        c=b[mesh]
        require(r.keys()==c.keys(), mesh)
        result['arrays']+=len(r)
        changes = [k for k in r if not np.array_equal(r[k],c[k])]
        result['exact']+=len(r)-len(changes)
        if not changes:
            continue
        result['nonBitExact'][mesh[1].split(b'\0')[0].decode()] = changes
        measure(r['Vertices#1'],c['Vertices#1'],'position',maxima)
        p,q=r['PolygonVertexIndex#1'],c['PolygonVertexIndex#1']
        face=corner=slice(None)
        if not np.array_equal(p,q):
            face,corner=face_order(p,q)
            result['reindexedFaces']+=int(np.count_nonzero(face!=np.arange(len(face))))
        require(np.array_equal(edge_pairs(p,r['Edges#1']),edge_pairs(q,c['Edges#1'])), 'edges')
        for key in r:
            leaf=key.split('/')[-1].split('#')[0]
            if leaf in ('Vertices','Edges','PolygonVertexIndex','NormalsIndex','UVIndex'):
                continue
            if leaf in ('Smoothing','Materials'):
                require(np.array_equal(r[key], c[key][face] if len(c[key])>1 else c[key]), key)
            elif leaf in ('Tangents','Binormals'):
                measure(r[key].reshape(-1,3), c[key].reshape(-1,3)[corner],
                        'tangent' if leaf=='Tangents' else 'bitangent', maxima)
            elif leaf in ('Normals','UV'):
                index = key[:-2]+'Index#1'
                n = 3 if leaf == 'Normals' else 2
                def values(g):
                    raw = g[key].reshape(-1,n)
                    return raw[g[index]] if index in g else raw
                measure(values(r), values(c)[corner], 'normal' if n==3 else 'uv', maxima)
            else:
                raise RuntimeError(key)
    return result


def glb_data(path):
    blob=path.read_bytes()
    magic,version,size,n,typ=struct.unpack_from('<4s4I',blob)
    require((magic,version,size,typ)==(b'glTF',2,len(blob),0x4e4f534a),path)
    scene=json.loads(blob[20:20+n])
    offset=28+n
    def view(i):
        v=scene['bufferViews'][i]
        pos=offset+v.get('byteOffset',0)
        return blob[pos:pos+v['byteLength']]
    def unpack(i):
        a=scene['accessors'][i]
        return np.frombuffer(view(a['bufferView']),dtype={5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']],
                             offset=a.get('byteOffset',0)).reshape(a['count'],-1)
    images=[view(im['bufferView']) for im in scene['images']]
    corners=[]
    for mesh in scene['meshes']:
        for p in mesh['primitives']:
            ix=unpack(p['indices']).ravel()
            corners.append({k:unpack(i)[ix] for k,i in p['attributes'].items()})
    for key in ['buffers','bufferViews','accessors']:
        scene.pop(key)
    return (scene,images),corners


def glb(ref,current):
    m,a=glb_data(ref)
    n,b=glb_data(current)
    require(m==n and len(a)==len(b),ref)
    maxima={}
    for u,v in zip(a,b):
        require(u.keys()==v.keys(),ref)
        for key in u:
            measure(u[key],v[key],{'POSITION':'position','NORMAL':'normal','TEXCOORD_0':'uv'}[key],maxima)
    return dict(source=sha(ref),generated=sha(current),maxComponentError=maxima,
                expandedCorners=sum(len(x['POSITION']) for x in a))
