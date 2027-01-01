"""Capture only the face sequence of the approved, already mounted CNC rail."""
from stage16 import *
from mesh16 import mesh
import numpy as np
def freeze():
    g='C-06';st=plan(g);inputs=st/rel(profile(g))
    info=load(inputs)
    mf=baseline(g)
    data={}
    for name in ['Exterior','OpticClear']:
        current=R/'FBX'/('SM_AKM_RedRidge_'+name+'_V4.fbx')
        require(sha(current)==mf[rel(current)]['sha256'],current)
        attrs,_=mesh(current)
        tri=attrs['/PolygonVertexIndex'][-3*728:].copy().reshape(-1,3)
        require((tri[:,2]<0).all()and (tri[:,:2]>=0).all(),current)
        tri[:,2]=-tri[:,2]-1;tri-=tri.min()
        require(tri.max()==387 and len(set(map(tuple,tri)))==728,current)
        data[current.name]=tri.tolist()
    order=R25/'rail_face_order.json';q=st/rel(order)
    with q.open('x',encoding='utf8')as f:json.dump(data,f,separators=(',',':'))
    info['files'][rel(order)]=dict(source=rel(order),sha=sha(q))
    p=st/rel(RAIL);code=p.read_text(encoding='utf8')
    code=code.replace('build_forward_lower_rail_mesh(uv_box, mat_cnc)','build_forward_lower_rail_mesh(uv_box, mat_cnc, fbx_name)')
    cut='    bmesh.ops.triangulate(bm, faces=bm.faces[:])'
    require(code.count(cut)==1,cut)
    code=code.replace(cut,cut+'''
    # The bevel emits identical oriented triangles in variable order. LOD reduction
    # breaks ties by input index. Validate every triangle before restoring the approved order.
    sequence = json.loads(Path(__file__).with_name('rail_face_order.json').read_bytes())[fbx_name]
    rank = {tuple(tri): i for i, tri in enumerate(sequence)}
    bm.verts.index_update()
    face_key = lambda f: tuple(v.index for v in f.verts)
    if len(rank) != len(bm.faces) or {face_key(f) for f in bm.faces} != set(rank):
        raise RuntimeError("Rail topology changed; regenerate the approved rail ordering")
    bm.faces.sort(key=lambda f: rank[face_key(f)])
    bm.faces.index_update()''')
    p.write_text(code,encoding='utf8',newline='\n')
    info['files'][rel(RAIL)]['sha']=sha(p)
    inputs.write_text(jsontext(info),encoding='utf8',newline='\n')
    trial=WORK/g/'Trial'
    require(trial.resolve()==trial and trial.is_relative_to(ROOT/'Work'/BATCH)and not (trial.parent/'Unsorted').exists(),trial)
    trial.rename(trial.parent/'Unsorted')
if __name__=='__main__':freeze()
