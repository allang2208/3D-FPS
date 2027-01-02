from pathlib import Path
import os,sys,struct,types,json,hashlib,subprocess,shutil
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import argparse, collections
BLENDER=Path(os.environ.get('FPS_BLENDER_EXE','E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'))
def sha(path):
    with path.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(path,doc):
    with path.open('x',encoding='utf8')as f:json.dump(doc,f,ensure_ascii=False,indent=2)
def load(p):return json.loads(p.read_bytes())
def vecs(obj,k):return [x for x in obj.elems if x.id==k.encode('ascii')]
def child(obj,k):return vecs(obj,k)[0]
def prop(obj,k):return child(obj,k).props[0]
def vec(obj,k):return np.asarray(prop(obj,k))
def need(check,reason):
    if not check:raise ValueError(reason)
def register():
    data=BLENDER.parent/'5.1/scripts/addons_core/io_scene_fbx'
    package=types.ModuleType('bench_fbx');package.__path__=[str(data)];sys.modules['bench_fbx']=package
    from bench_fbx import parse_fbx,encode_bin
    return parse_fbx,encode_bin

def model(path,parse):
    data,ver=parse.parse(str(path))
    objs=child(data,'Objects');g=child(objs,'Geometry')
    mats=[e.props[1].split(b'\x00')[0].decode()for e in vecs(objs,'Material')]
    need(len(mats)==14 and len(vecs(objs,'Geometry'))==1,'R3 material schema')
    v=vec(g,'Vertices').reshape(-1,3)
    ids=vec(g,'PolygonVertexIndex').reshape(-1,3).copy()
    need(np.all(ids[:,2]<0)and np.all(ids[:,:2]>=0),'Triangle source required')
    ids[:,2]=~ids[:,2]
    material=vec(child(g,'LayerElementMaterial'),'Materials')
    color=child(g,'LayerElementColor');norm=child(g,'LayerElementNormal');uv=child(g,'LayerElementUV')
    cid=vec(color,'ColorIndex');nid=vec(norm,'NormalsIndex');uid=vec(uv,'UVIndex')
    N=vec(norm,'Normals').reshape(-1,3)
    C=vec(color,'Colors').reshape(-1,4)
    U=vec(uv,'UV').reshape(-1,2)
    return dict(data=data,ver=ver,g=g,mats=mats,points=v,ids=ids,material=material,cid=cid,nid=nid,uid=uid,N=N,C=C,U=U)
def triangles(v,f):
    area=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
    length=np.linalg.norm(area,axis=1)
    return area/np.maximum(length[:,None],1e-22),length
def panels(m,work):
    f=m['ids'];v=m['points'];vid=f.ravel()
    area=triangles(v,f)[1]
    m['good']=(area>1.e-10)
    n,components=connected_components(coo_matrix((np.ones(len(vid)),(vid,np.roll(f,1,1).ravel())),shape=(len(v),len(v))),directed=False)
    labels=components[f[:,0]]
    order=np.flatnonzero(m['good'])
    order=order[np.argsort(labels[order],kind='stable')]
    groups=np.split(order,np.flatnonzero(np.diff(labels[order]))+1)
    # Original FBX UV table indices identify the painted islands.
    A=m['U'][m['uid']];B=m['C'][m['cid'],:3];N=m['N'][m['nid']]
    attr=np.column_stack((N,A,B)).astype('<f4')
    # Boundary preservation includes each mate on a coincident seam.
    packed=(vid.astype('<i8')<<32)+m['uid']
    shell_locks=np.unique(np.r_[v.argmin(0),v.argmax(0)])
    streams=[]
    with (work/'panels.bin').open('xb')as b:
        b.write(struct.pack('<I',len(groups)))
        for group in groups:
            corners=(group[:,None]*3+np.arange(3)).reshape(-1)
            mat=np.unique(m['material'][group])
            index,rev=np.unique(packed[corners],return_index=True,return_inverse=True)[1:]
            selected=corners[index]
            pv=vid[selected];xyz=v[pv]
            # Pin one extreme vertex for each axis per shell. End points on
            # the thermometer and frame cannot drift or be silently removed.
            locks=np.zeros(len(selected),'<u4')
            locks[xyz.argmin(0)]=2;locks[xyz.argmax(0)]=2
            locks[np.isin(pv,shell_locks)]=2
            count=np.bincount(rev)
            normals=np.column_stack([np.bincount(rev,weights=k)for k in attr[corners,:3].T])
            nsize=np.linalg.norm(normals,axis=1)
            avg=normals/np.maximum(nsize[:,None],1e-8)
            prop=attr[selected].copy()
            prop[:,:3]=avg
            # Prevent collapse across the sharper transitions of large fixtures.
            if np.ptp(xyz,axis=0).max()>10:
                locks[(nsize<count*.79)&(locks==0)]=1
            b.write(struct.pack('<III',int(mat[0])if len(mat)==1 else 999,len(selected),len(group)))
            for part,dt in [(selected,'<u4'),(xyz,'<f4'),(prop,'<f4'),(locks,'<u4'),(rev,'<u4')]:
                np.ascontiguousarray(part,dtype=dt).tofile(b)
    m['groups']=groups
    return groups
