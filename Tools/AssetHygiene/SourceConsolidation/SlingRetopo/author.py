"""Transfer the registered UE donor corners without changing coordinate space,
materiel order, normal islands or UV charts. Emit four independent authored levels."""
import json, sys, hashlib, types, os, array, subprocess
from pathlib import Path as P
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def element(node,k):return next(c for c in node.elems if c.id==k.encode())
def arr(node,k):return np.asarray(element(node,k).props[0])
def unique_rows(x):
    a=np.ascontiguousarray(x)
    return np.unique(a.view(np.dtype((np.void,a.dtype.itemsize*a.shape[1]))).ravel(),return_index=True,return_inverse=True)[1:]
def components(points,faces):
    a=faces[:,[0,1,2]].ravel()
    b=faces[:,[1,2,0]].ravel()
    matrix=coo_matrix((np.ones(len(a),np.uint8),(a,b)),shape=(len(points),len(points))).tocsr()
    count,labels=connected_components(matrix,directed=False,return_labels=True)
    return labels

def author(name,rec):
    file=source/rec['file']
    require(sha(file)==rec['fbx_sha256'],name)
    tree,version=parse_fbx.parse(str(file))
    ob=element(tree,'Objects')
    g=element(ob,'Geometry')
    p=arr(g,'Vertices').reshape(-1,3)
    index=arr(g,'PolygonVertexIndex').astype(np.int32,copy=True)
    require((index.reshape(-1,3)[:,2]<0).all()and(index.reshape(-1,3)[:,:2]>=0).all(),'Non triangle')
    index[index<0]=~index[index<0]
    matnode=element(g,'LayerElementMaterial')
    m=arr(matnode,'Materials').astype(np.int32)
    require(len(index)==len(m)*3 and len(m)==rec['triangles'][0],name)
    uvnode=element(g,'LayerElementUV')
    uv=arr(uvnode,'UV').reshape(-1,2)[arr(uvnode,'UVIndex')]
    normnode=element(g,'LayerElementNormal')
    norm=arr(normnode,'Normals').reshape(-1,3)
    tangent=arr(element(g,'LayerElementTangent'),'Tangents').reshape(-1,3)
    bitangent=arr(element(g,'LayerElementBinormal'),'Binormals').reshape(-1,3)
    handed=(np.einsum('ij,ij->i',np.cross(tangent,norm),bitangent)>0).astype(np.int32)
    require(np.isfinite(p).all()and np.isfinite(uv).all()and np.isfinite(norm).all(),name)
    slots=rec['slots'];materials=[q for q in ob.elems if q.id==b'Material']
    require(len(slots)==len(materials) and sorted(np.unique(m))==list(range(len(slots))),'material slots')
    for slot,material in zip(slots,materials):
        require(material.props[1].split(b'\x00')[0].decode()==slot['material'].split('.')[-1],material.props[1])
        material.props[1]=slot['slot'].encode()+b'\x00\x01Material'
    # Use the same control point only for a continuous panel. Mirrored charts
    # and hard normals have separate corner records, even at equal positions.
    body=np.flatnonzero(np.repeat(m==0,3))
    caps=np.flatnonzero(np.repeat(m!=0,3))
    keys=np.column_stack([index[body],norm[body],uv[body],handed[body]])
    first,inv=unique_rows(keys)
    orig=body[first];pidx=index[orig];pos=p[pidx].astype('<f4')
    attr=np.column_stack((norm[orig],uv[orig])).astype('<f4')
    idx=inv.ravel().astype('<u4')
    shells=components(p,index[body].reshape(-1,3))
    order=shells[pidx]
    labels=np.unique(order);sizes=np.bincount(order)
    protected=set()
    for s in labels:
        if sizes[s]<20:continue
        ids=np.flatnonzero(order==s)
        protected.update(pidx[ids[pos[ids].argmax(0)]])
        protected.update(pidx[ids[pos[ids].argmin(0)]])
    protected.update(p.argmax(0));protected.update(p.argmin(0))
    if len(caps):
        border_points=p[np.unique(index[caps])]
        # Both sewn strap sockets keep the sealed cap and immediately adjacent fabric.
        from scipy.spatial import cKDTree
        dist,_=cKDTree(border_points).query(p,workers=1)
        protected.update(np.flatnonzero(dist<.155))
    locked=np.isin(pidx,list(protected)).astype(np.uint8)
    part=work/name;part.mkdir()
    for key,values in [('pos',pos),('tri',idx),('attr',attr),('locks',locked)]:values.tofile(part/(key+'.bin'))
    subprocess.run([node,source/'panels.mjs',part,source/'meshopt_simplifier.mjs',name],check=True,cwd=source)
    report=json.loads((part/'report.json').read_bytes())
    levels=[]
    for lod,row in enumerate(report):
        poly=np.fromfile(part/('indices%d.bin'%lod),dtype='<u4')
        require(len(poly)==3*row['triangles'],'solver stream')
        corners=orig[poly]
        # Keep small hardware and closed shells even if absent from the solver output.
        lost=np.setdiff1d(labels,np.unique(shells[index[corners]]))
        keep=body[np.isin(shells[index[body]],lost)]
        body_out=np.r_[corners,keep]
        selected=np.r_[body_out,caps]
        regions=np.r_[np.zeros(len(body_out)//3,np.int32),m[m!=0]]
        vertex,vi=np.unique(index[selected],return_inverse=True)
        new=p[vertex]
        require(np.array_equal(new.min(axis=0),p.min(axis=0))and np.array_equal(new.max(axis=0),p.max(axis=0)),'bounds drift')
        require(set(index[caps])<=set(vertex),'port')
        filename=rec['package'].rsplit('/',1)[1]+(''if lod==0 else '_LOD'+str(lod))+'.fbx'
        f=dest/(P(filename).stem+'.npz')
        require(not f.exists(),f)
        before=vi.ravel().reshape(-1,3)
        # Keep the source normals and UV per corner, including both sealed ports.
        np.savez(f,pos=new,tri=before,uv=uv[selected],norm=norm[selected],mat=regions)
        output=dict(file=filename,lod=lod,sha256=sha(f),triangles=len(selected)//3,positions=len(vertex),sections=np.bincount(regions).tolist(),lockedControls=len(protected),controlVertices=len(p),chartVertices=len(orig),restoredShells=len(lost),errorMetric=row['error'],errorLimit=row['limit'],boundsFBX=[new.min(0).tolist(),new.max(0).tolist()])
        print(name,lod,output['triangles'],output['positions'],output['chartVertices'],output['sections'],round(output['errorMetric'],5),flush=True)
        levels.append(output)
    return levels

if __name__=='__main__':
    source=P(__file__).resolve().parent
    dest=P(sys.argv[1]);dest.mkdir(parents=True,exist_ok=False)
    work=P(sys.argv[2]);work.mkdir(parents=True,exist_ok=False)
    node=sys.argv[3]
    pkg=types.ModuleType('io_scene_fbx')
    pkg.__path__=[str(P(sys.argv[4])/'5.1/scripts/addons_core/io_scene_fbx')]
    sys.modules['io_scene_fbx']=pkg
    from io_scene_fbx import parse_fbx
    config=json.loads((source/'models.json').read_bytes())
    recipe={k:author(k,v['record'])for k,v in config.items()}
    with (dest/'levels.json').open('x',encoding='utf8')as f:json.dump(recipe,f,indent=2)
